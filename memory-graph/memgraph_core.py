#!/usr/bin/env python3
"""Shared analysis core for the memory-graph tools.

This is the foundation the three consumers sit on top of:
  - build_memory_graph.py   (the interactive viz: stats + spark target)
  - memgraph_mcp.py         (MCP server: agents query the structure)
  - memgraph_hook.py        (write-time self-maintenance)

It owns the parse (memory dir discovery + [[wikilink]] resolution), the
graph, and the InfraNodus-grade analysis: betweenness (bridge nodes),
ranked structural gaps (the holes worth bridging), a discourse-health read
(focused / diversified / dispersed / biased), k-hop neighbourhoods, and
near-duplicate detection. Pure functions take primitive graph pieces so the
viz can feed its OWN parsed graph (no double-parse drift); the Graph class is
a convenience wrapper for standalone callers (MCP, hook).

Pure Python, no third-party deps (Brandes betweenness, label-propagation
communities, TF-IDF). Optional: Ollama for suggest_bridge (the spark).
"""
import os, re, json, glob, math, random, collections, urllib.request


# ──────────────────────────── memory dir + parse ────────────────────────────
def find_memory_dir():
    """Locate THIS project's auto-memory dir without hardcoding the cwd-encoding.

    Claude Code names each project dir under <config>/projects/ by the project
    root's absolute path with '/' -> '-' (e.g. /home/me -> -home-me). Sessions
    run with cwd = the project root, so we encode that (and $HOME, since these
    sessions start from ~/). If the guess misses, discover it by glob.
    """
    config = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.expanduser("~/.claude")
    projects = os.path.join(config, "projects")
    for root in (os.getcwd(), os.path.expanduser("~")):
        cand = os.path.join(projects, os.path.abspath(root).replace("/", "-"), "memory")
        if os.path.isdir(cand):
            return cand
    found = [d for d in glob.glob(os.path.join(projects, "*", "memory")) if os.path.isdir(d)]
    if found:                       # ambiguous: prefer the most-populated memory dir
        return max(found, key=lambda d: len(glob.glob(os.path.join(d, "*.md"))))
    raise SystemExit("No Claude Code project memory directory found under " + projects)


def norm(s):
    return re.sub(r'[_\s]+', '-', s.strip().lower())


# ──────────────────────────── loading notes (one or all stores) ─────────────
# source "claude": the Claude Code memory dir only (bare ids = file stems).
# source "all" (default): the consolidated store as agent-memory-bridge sees it
# (all Claude Code project memories, Codex session summaries, the neutral shared
# notes). Notes of the home Claude memory keep bare ids, so saved sparks, quorum
# verdicts, the hook and the MCP tools still match; the rest get qualified ids
# ("claude:<project>/<slug>", "codex:rollout/<slug>", "neutral:<slug>").
_REPO = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))


def _bridge_python():
    """A Python that can import agent_memory_bridge: env override, then this
    checkout's .venv, then the `uv tool` / pipx install, then the current one."""
    env = os.environ.get("MEMORY_GRAPH_BRIDGE_PYTHON")
    if env:
        return os.path.expanduser(env)
    for cand in (os.path.join(_REPO, ".venv", "bin", "python"),
                 os.path.expanduser("~/.local/share/uv/tools/agent-memory-bridge/bin/python"),
                 os.path.expanduser("~/.local/pipx/venvs/agent-memory-bridge/bin/python")):
        if os.access(cand, os.X_OK):
            return cand
    import sys
    return sys.executable


BRIDGE_PYTHON = _bridge_python()

# Runtime state (saved sparks, quorum queue + verdicts, last build) lives outside
# the checkout, next to the bridge's other state.
STATE_DIR = os.path.expanduser(os.environ.get("MEMORY_GRAPH_STATE_DIR") or os.path.join(
    os.environ.get("XDG_STATE_HOME") or "~/.local/state", "agent-memory-bridge", "memory-graph"))
# Codex aggregates: the session summaries carry the same content as separate notes.
FEDERATED_SKIP = {"codex:MEMORY", "codex:memory_summary", "codex:raw_memories"}


def federated_catalog():
    """[(qualified_id, path)] from agent-memory-bridge's build_catalog(), one id per file."""
    import subprocess
    code = ("import json; from agent_memory_bridge import core; "
            "print(json.dumps([[k, str(v)] for k, v in core.build_catalog().items()]))")
    env = dict(os.environ)   # a checkout without an install: import from src/
    env["PYTHONPATH"] = os.pathsep.join(filter(None, [os.path.join(_REPO, "src"), env.get("PYTHONPATH")]))
    p = subprocess.run([BRIDGE_PYTHON, "-c", code], capture_output=True, text=True, timeout=60, env=env)
    if p.returncode != 0:
        raise RuntimeError("agent-memory-bridge catalog failed: " + p.stderr.strip()[-200:])
    seen, out = set(), []
    for qid, path in json.loads(p.stdout):
        real = os.path.realpath(path)
        if real in seen:            # the bridge also lists short aliases of project dirs
            continue
        seen.add(real)
        out.append((qid, path))
    return out


def _fm(txt, key):
    m = re.search(rf'^{key}:\s*(.+)$', txt, re.M)
    return m.group(1).strip().strip("'\"") if m else ""


def _claude_note(key, txt, scope, label=None):
    m = re.search(r'^\s*type:\s*(\w+)', txt, re.M)
    return dict(id=key, type=(m.group(1) if m else "project"), store="claude", scope=scope,
                name=_fm(txt, "name") or key.rsplit("/", 1)[-1], desc=_fm(txt, "description"),
                label=label or key.replace("_", " "), text=txt)


def load_notes(memdir=None, source=None):
    """{id: node} and {id: [raw wikilink targets]} for the chosen source."""
    source = source or os.environ.get("MEMORY_GRAPH_SOURCE", "all")
    memdir = memdir or find_memory_dir()
    nodes, raw = {}, {}
    for fn in sorted(os.listdir(memdir)):
        if fn.endswith(".md") and fn != "MEMORY.md":
            key = fn[:-3]
            txt = open(os.path.join(memdir, fn), encoding="utf-8").read()
            nodes[key] = _claude_note(key, txt, "home")
    if source == "all":
        home = os.path.realpath(memdir)
        for qid, path in federated_catalog():
            if qid in FEDERATED_SKIP or os.path.basename(path) == "MEMORY.md":
                continue
            if os.path.realpath(os.path.dirname(path)) == home:
                continue                                   # already loaded with bare ids
            try:
                txt = open(path, encoding="utf-8").read()
            except OSError:
                continue
            store, _, rest = qid.partition(":")
            if store == "claude":
                proj, _, slug = rest.partition("/")
                short = re.sub(r'^Projects-', '', proj)
                nodes[qid] = _claude_note(qid, txt, proj, label=f"{slug.replace('_', ' ')} · {short}")
            elif store == "codex":
                slug = rest.rsplit("/", 1)[-1]
                head = re.search(r'^#\s+(.+)$', txt, re.M)
                title = head.group(1).strip() if head else slug
                nice = re.sub(r'^\d{4}-\d\d-\d\dT[\d-]+-\w{4}-', '', slug).replace("_", " ")
                nodes[qid] = dict(id=qid, type="codex", store="codex", scope="codex", name=nice,
                                  desc=title[:220], label=nice, text=txt)
            elif store == "neutral":
                title = re.sub(r'\s+', ' ', _fm(txt, "title")) or rest
                body = re.sub(r'^---[\s\S]*?---\s*', '', txt).strip().split("\n", 1)[0]
                nice = re.sub(r'^\d{4}-\d\d-\d\d-', '', rest)
                nice = re.sub(r'-[0-9a-f]{8}$', '', nice).replace("-", " ")
                nodes[qid] = dict(id=qid, type="shared", store="shared", scope="neutral", name=title,
                                  desc=body[:220], label=nice[:60], text=txt)
    for key, d in nodes.items():
        raw[key] = re.findall(r'\[\[([a-z0-9_-]+)\]\]', d["text"]) if d["store"] == "claude" else []
    return nodes, raw


def link_edges(nodes, raw):
    """(undirected, directed) edge sets from [[wikilinks]]. A link resolves in its
    note's own scope (a Claude project) first, then in the home memory."""
    by_scope = {}
    for key, d in nodes.items():
        by_scope.setdefault(d.get("scope", "home"), {})
    alias = {}
    for key, d in nodes.items():
        sc = alias.setdefault(d.get("scope", "home"), {})
        stem = key.rsplit("/", 1)[-1]
        sc[norm(stem)] = key
        sc.setdefault(norm(d["name"]), key)

    def resolve(tgt, scope):
        n = norm(tgt)
        for sc in dict.fromkeys((scope, "home")):
            amap = alias.get(sc, {})
            if n in amap:
                return amap[n]
        best = None
        for sc in dict.fromkeys((scope, "home")):
            for nk, k in alias.get(sc, {}).items():
                if n.startswith(nk) or nk.startswith(n):
                    if best is None or len(nk) > len(norm(best.rsplit("/", 1)[-1])):
                        best = k
            if best:
                return best
        return None

    und, dirs = set(), set()
    for src, tgts in raw.items():
        for t in tgts:
            dst = resolve(t, nodes[src].get("scope", "home"))
            if dst and dst != src:
                und.add(tuple(sorted((src, dst))))
                dirs.add((src, dst))
    return und, dirs


def similar_edges(vecs, edges, k=2, thr=0.08):
    """Inferred, layout-only links: each note without any [[link]] gets its k most
    similar notes (TF-IDF cosine >= thr). Never fed to health/bridges/gaps."""
    linked = {x for e in edges for x in e}
    out = set()
    keys = list(vecs)
    for a in keys:
        if a in linked:
            continue
        scored = sorted(((cos(vecs[a], vecs[b]), b) for b in keys if b != a), reverse=True)[:k]
        for c, b in scored:
            if c >= thr:
                out.add(tuple(sorted((a, b))))
    return out - set(edges)


class Graph:
    """Parsed memory graph + lazily-computed analysis."""

    def __init__(self, memdir=None, source=None):
        self.memdir = memdir or find_memory_dir()
        self.source = source or os.environ.get("MEMORY_GRAPH_SOURCE", "all")
        self.nodes = {}            # key -> {id,type,store,scope,name,desc,label,text}
        self.raw_links = {}        # key -> [link targets, as written]
        self.edges = set()         # undirected, sorted tuples (springs, degree, communities)
        self.directed = set()      # (src, dst) — src references dst
        self.adj = {}              # key -> set(undirected neighbours)
        self.deg = {}
        self.indeg = {}
        self.outdeg = {}
        self._vecs = None          # TF-IDF vectors (lazy)
        self._comms = None         # communities (lazy)
        self._parse()

    def _parse(self):
        self.nodes, self.raw_links = load_notes(self.memdir, self.source)
        self.edges, self.directed = link_edges(self.nodes, self.raw_links)

        self.adj = {k: set() for k in self.nodes}
        self.deg = {k: 0 for k in self.nodes}
        self.indeg = {k: 0 for k in self.nodes}
        self.outdeg = {k: 0 for k in self.nodes}
        for a, b in self.edges:
            self.adj[a].add(b); self.adj[b].add(a)
            self.deg[a] += 1; self.deg[b] += 1
        for s, t in self.directed:
            self.outdeg[s] += 1; self.indeg[t] += 1

    # ---- lazy derived structures ----
    @property
    def vecs(self):
        if self._vecs is None:
            self._vecs = tfidf({k: d["text"] for k, d in self.nodes.items()})
        return self._vecs

    @property
    def comms(self):
        if self._comms is None:
            self._comms = detect_communities(list(self.nodes), self.edges)
        return self._comms

    # ---- convenience wrappers (for standalone MCP / hook callers) ----
    def betweenness(self):
        return betweenness(self.adj)

    def health(self):
        return health(self.comms, self.edges, self.deg)

    def gaps(self, min_side=3, top=5):
        return gaps(self.comms, self.vecs, self.edges, self.deg, min_side=min_side, top=top)

    def neighbors(self, node, hops=2):
        return neighbors(self.adj, node, hops=hops)

    def near_duplicates(self, thr=0.6):
        return near_duplicates(self.vecs, thr=thr, edges=self.edges)

    def orphans(self):
        return sorted(k for k in self.nodes if self.deg[k] == 0)

    def label(self, key):
        return self.nodes[key]["name"] if key in self.nodes else key


# ──────────────────────────── TF-IDF (semantic distance) ────────────────────
_STOP = set((
    "the a an and or of to in on for with is are was were be been being this that these those "
    "it its as at by from into over under not no nor but if then else than so such can could may might "
    "will would should we our you your they them their about which who what when where why how all any "
    "both each more most other some only own same too very via per vs etc une des les pour avec sur dans "
    "est sont was now into out off don can't doesn won").split())


def _tokens(text):
    text = re.sub(r'`[^`]*`', ' ', text)              # strip code spans
    text = re.sub(r'\[\[[a-z0-9_-]+\]\]', ' ', text)  # strip wikilinks
    return [t for t in re.findall(r'[a-zA-Z][a-zA-Z0-9_]{2,}', text.lower()) if t not in _STOP]


def tfidf(docs):
    tf = {k: collections.Counter(_tokens(t)) for k, t in docs.items()}
    df = collections.Counter()
    for c in tf.values():
        df.update(c.keys())
    N = max(1, len(docs)); vecs = {}
    for k, c in tf.items():
        v = {t: (1 + math.log(f)) * math.log((N + 1) / (df[t] + 1)) for t, f in c.items()}
        nrm = math.sqrt(sum(w * w for w in v.values())) or 1.0
        vecs[k] = {t: w / nrm for t, w in v.items()}
    return vecs


def cos(a, b):
    if len(a) > len(b):
        a, b = b, a
    return sum(w * b.get(t, 0.0) for t, w in a.items())


def centroid(members, vecs):
    acc = collections.defaultdict(float)
    for m in members:
        for t, w in vecs[m].items():
            acc[t] += w
    n = len(members) or 1
    v = {t: w / n for t, w in acc.items()}
    nrm = math.sqrt(sum(w * w for w in v.values())) or 1.0
    return {t: w / nrm for t, w in v.items()}


# ──────────────────────────── communities (label propagation) ───────────────
def detect_communities(ids, edges, seed=20260527):
    rng = random.Random(seed)
    adjm = {n: set() for n in ids}
    for a, b in edges:
        adjm[a].add(b); adjm[b].add(a)
    label = {n: n for n in ids}; order = list(ids)
    for _ in range(40):                               # label propagation, async
        rng.shuffle(order); changed = False
        for n in order:
            if not adjm[n]:
                continue
            cnt = collections.Counter(label[m] for m in adjm[n])
            mx = max(cnt.values())
            best = sorted(l for l, c in cnt.items() if c == mx)
            new = best[rng.randrange(len(best))]      # random tie-break
            if new != label[n]:
                label[n] = new; changed = True
        if not changed:
            break
    comm = collections.defaultdict(list)
    for n, l in label.items():
        comm[l].append(n)
    return list(comm.values())


# ──────────────────────────── betweenness (Brandes) ─────────────────────────
def betweenness(adj):
    """Exact betweenness centrality, unweighted undirected (Brandes 2001).

    A node's score is how often it lies on shortest paths between other pairs —
    the bridge nodes whose removal fragments the graph. Cheap at this N; O(VE)."""
    nodes = list(adj)
    CB = {v: 0.0 for v in nodes}
    for s in nodes:
        S = []
        P = {w: [] for w in nodes}
        sigma = {w: 0 for w in nodes}; sigma[s] = 1
        dist = {w: -1 for w in nodes}; dist[s] = 0
        Q = collections.deque([s])
        while Q:
            v = Q.popleft(); S.append(v)
            for w in adj[v]:
                if dist[w] < 0:
                    dist[w] = dist[v] + 1; Q.append(w)
                if dist[w] == dist[v] + 1:
                    sigma[w] += sigma[v]; P[w].append(v)
        delta = {w: 0.0 for w in nodes}
        while S:
            w = S.pop()
            for v in P[w]:
                delta[v] += (sigma[v] / sigma[w]) * (1 + delta[w])
            if w != s:
                CB[w] += delta[w]
    for v in CB:                                      # undirected: each pair twice
        CB[v] /= 2.0
    n = len(nodes)
    if n > 2:
        scale = 2.0 / ((n - 1) * (n - 2))             # normalise to [0,1]
        for v in CB:
            CB[v] *= scale
    return CB


# ──────────────────────────── modularity + health ──────────────────────────
def modularity(comms, edges, deg):
    """Newman-Girvan modularity Q of the community partition."""
    m = len(edges)
    if m == 0:
        return 0.0
    comm_of = {}
    for i, c in enumerate(comms):
        for n in c:
            comm_of[n] = i
    e = collections.defaultdict(float)                # within-community edges
    a = collections.defaultdict(float)                # degree mass per community
    for u, v in edges:
        if comm_of.get(u) == comm_of.get(v):
            e[comm_of[u]] += 1
    for n, d in deg.items():
        c = comm_of.get(n)
        if c is not None:
            a[c] += d
    return sum(e[c] / m - (a[c] / (2 * m)) ** 2 for c in set(comm_of.values()))


def health(comms, edges, deg):
    """Discourse-structure read, echoing InfraNodus' four states.

    Heuristic over modularity Q + community-size distribution:
      biased      — one cluster dominates (>half the nodes); single-topic skew.
      dispersed   — many tiny/disconnected clusters; fragmented, weak structure.
      focused     — few (<=3) sizeable clusters; a clear main thread.
      diversified — several balanced, inter-connected clusters; the ideation sweet spot.
    """
    # Unlinked notes (each its own one-note "community") add no structure; with the
    # consolidated store most Codex/shared notes are unlinked, so leave them out.
    comms = [c for c in comms if len(c) > 1 or any(deg.get(x) for x in c)]
    n = sum(len(c) for c in comms) or 1
    sizeable = [c for c in comms if len(c) >= 3]
    big = max((len(c) for c in comms), default=0)
    tiny = sum(1 for c in comms if len(c) <= 2)
    Q = modularity(comms, edges, deg)
    if big / n > 0.5:
        state = "biased"
    elif tiny >= max(3, len(comms) * 0.6) and Q > 0.6:
        state = "dispersed"
    elif len(sizeable) <= 3:
        state = "focused"
    else:
        state = "diversified"
    return {"state": state, "Q": round(Q, 3),
            "communities": len(comms), "sizeable": len(sizeable),
            "largest_frac": round(big / n, 3)}


# ──────────────────────────── structural gaps (the holes) ───────────────────
def gaps(comms, vecs, edges, deg, min_side=3, top=5):
    """Rank the structural holes worth bridging (the InfraNodus move).

    A gap scores high when two SIZEABLE clusters are semantically distant,
    comparably-sized (balanced), and sparsely connected (few/no edges between).
    Returns ranked dicts with the highest-degree node on each side as anchor."""
    cs = [c for c in comms if len(c) >= min_side]
    if len(cs) < 2:
        return []
    comm_of = {}
    for i, c in enumerate(cs):
        for n in c:
            comm_of[n] = i
    inter = collections.Counter()                     # edges crossing each pair
    for u, v in edges:
        ci, cj = comm_of.get(u), comm_of.get(v)
        if ci is not None and cj is not None and ci != cj:
            inter[tuple(sorted((ci, cj)))] += 1
    cents = [centroid(c, vecs) for c in cs]
    anchor = lambda mem: max(mem, key=lambda m: deg.get(m, 0))
    out = []
    for i in range(len(cs)):
        for j in range(i + 1, len(cs)):
            d = 1.0 - cos(cents[i], cents[j])         # semantic distance
            ie = inter.get((i, j), 0)
            si, sj = len(cs[i]), len(cs[j])
            balance = min(si, sj) / max(si, sj)       # 1.0 = perfectly balanced
            sparsity = 1.0 / (1.0 + ie)               # 1.0 = no edges between
            score = d * (0.5 + 0.5 * balance) * sparsity
            out.append({
                "a": anchor(cs[i]), "b": anchor(cs[j]),
                "am": cs[i], "bm": cs[j],
                "dist": round(d, 3), "inter": ie, "sizes": [si, sj],
                "score": round(score, 3),
            })
    out.sort(key=lambda g: g["score"], reverse=True)
    return out[:top]


# ──────────────────────────── neighbours + near-duplicates ──────────────────
def neighbors(adj, node, hops=2):
    """k-hop neighbourhood of a node -> {neighbour: hop-distance}."""
    if node not in adj:
        return {}
    dist = {node: 0}; frontier = [node]
    for h in range(1, hops + 1):
        nxt = []
        for u in frontier:
            for w in adj[u]:
                if w not in dist:
                    dist[w] = h; nxt.append(w)
        frontier = nxt
    dist.pop(node, None)
    return dist


def near_duplicates(vecs, thr=0.6, edges=None):
    """Pairs whose TF-IDF cosine >= thr — candidate duplicates / merge targets.

    If `edges` given, flag whether the pair is already linked (high similarity
    + already linked is fine; high similarity + unlinked is the interesting case)."""
    linked = set(edges) if edges else set()
    ks = list(vecs); out = []
    for i in range(len(ks)):
        for j in range(i + 1, len(ks)):
            c = cos(vecs[ks[i]], vecs[ks[j]])
            if c >= thr:
                pair = tuple(sorted((ks[i], ks[j])))
                out.append({"a": pair[0], "b": pair[1], "cos": round(c, 3),
                            "linked": pair in linked})
    out.sort(key=lambda x: x["cos"], reverse=True)
    return out


# ──────────────────────────── the spark (Ollama bridge) ─────────────────────
# One prompt for the build-time spark AND the browser's live reflection (the
# builder ships BRIDGE_PROMPT to the page), so the two never drift apart.
# "No real bridge" is a first-class answer: forcing a bridge between unrelated
# clusters makes small models stitch keywords together and invent facts.
BRIDGE_PROMPT = {
    "intro": (
        "You look for connections between distant parts of the user's knowledge graph. "
        "First decide honestly whether a GENUINE bridge exists between {what}. Most distant pairs "
        "have none, and saying so is a good, useful answer.\n"
        "A bridge is genuine only if a specific mechanism, method or finding from one side would "
        "change what the user does or understands on the other side. Shared vocabulary, loose analogies "
        "(\"both are state machines\", \"both use thresholds\") and generic advice do NOT count.\n"
        "Use only facts stated below. Do not invent devices, results or open problems. If a note says "
        "something is DONE, SOLVED or a dead end, do not propose to solve it again.\n\n"),
    "deepen": "Look for a sharper, more specific bridge than an obvious one, but NONE is still allowed. ",
    "format": (
        "Reply in EXACTLY one of these two formats, nothing else, no markdown:\n\n"
        "VERDICT: NONE\nREASON: <one sentence: why these two do not genuinely meet>\n\n"
        "or\n\n"
        "VERDICT: BRIDGE\nTITLE: <max 6 words>\nIDEA: <one concrete sentence, max 40 words>\n"
        "WHY: <one sentence: what exactly carries over, and why it is not a surface match>\n"
        "RATING: <1-5: 5 = would clearly change the user's work, 1 = a stretch>\n\n"),
    "temperature": 0.7,
    "num_predict": 1800,
    "excerpt": 700,
}


def parse_bridge(out, trace=""):
    """Parse a model reply to BRIDGE_PROMPT. Returns a dict with none=True (+reason)
    or title/idea/why/rating/trace. Mirrors parseLive() in the builder's JS."""
    clean = lambda s: re.sub(r'\s+', ' ', s.strip().strip('*#:').strip())

    def field(label, stops):
        m = re.search(rf'{label}:\s*([\s\S]*?)(?:\n\s*(?:{stops}):|$)', out)
        return clean(m.group(1)) if m else ""

    verdict = field("VERDICT", "REASON|TITLE|IDEA|WHY|RATING").upper()
    title = field("TITLE", "IDEA|WHY|RATING")[:80]
    if (verdict.startswith("NONE") or re.match(r'\s*NONE\b', out, re.I)
            or (not title and not verdict.startswith("BRIDGE")) or title.upper() == "NONE"):
        reason = field("REASON", "VERDICT|TITLE|IDEA|WHY|RATING")[:320]
        return {"none": True, "reason": reason, "trace": re.sub(r'\s+', ' ', trace)[:2200]}
    return {"title": title or "Untitled bridge",
            "idea": field("IDEA", "WHY|RATING")[:320] or clean(out)[:320],
            "why": field("WHY", "RATING")[:320],
            "rating": (re.search(r'RATING:\s*([1-5])', out) or [None, "?"])[1],
            "trace": re.sub(r'\s+', ' ', trace)[:2200]}


def _ollama_generate(model, prompt, timeout, think=True):
    body = {"model": model, "prompt": prompt, "stream": False, "think": think,
            # think:true spends num_predict on reasoning first, then the answer;
            # too small a budget lets a long trace starve the answer lines.
            "options": {"temperature": BRIDGE_PROMPT["temperature"],
                        "num_predict": BRIDGE_PROMPT["num_predict"]}}
    req = urllib.request.Request("http://localhost:11434/api/generate", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        detail = e.read().decode(errors="replace")
        if think and "think" in detail.lower():          # model without thinking support
            return _ollama_generate(model, prompt, timeout, think=False)
        raise RuntimeError(f"HTTP {e.code}: {detail[:80]}") from e


def suggest_bridge(nodes, sel, model=None, timeout=180):
    """Ask the local LLM whether a genuine bridge exists between two distant clusters.

    A PROVOCATION, never an asserted link — callers display it, never write it.
    Returns {a,b,title,idea,why,trace,rating,model,dist}, or {a,b,none,reason,...}
    when the model finds no genuine bridge, or {error}, or None.
    `nodes` is the {key: node-dict} map; `sel` is a gap/pick dict with a, b
    (anchors) and am, bm (members)."""
    if not sel or os.environ.get("MEMORY_GRAPH_NO_SPARK"):
        return None
    model = model or os.environ.get("MEMORY_GRAPH_MODEL", "gemma4:latest")   # or cloud:codex / cloud:deepseek
    cloud = model in CLOUD_MODELS
    if cloud and (cloud_excluded(sel["a"]) or cloud_excluded(sel["b"])):
        return {"error": "gap anchor is never sent to a cloud model"}
    n_ex = BRIDGE_PROMPT["excerpt"]

    def ctx(aid, mem):
        if cloud:
            mem = [m for m in mem if not cloud_excluded(m)]
        nd = nodes[aid]
        body = re.sub(r'^---[\s\S]*?---\s*', '', nd["text"]).replace("\n", " ")[:n_ex]
        others = "\n".join(f'    - {nodes[m]["name"]}: {nodes[m]["desc"][:140]}'
                            for m in mem[:8] if m != aid)
        return f'hub: {nd["name"]}\n  summary: {nd["desc"]}\n  excerpt: {body}\n  other notes:\n{others}'

    prompt = (BRIDGE_PROMPT["intro"].format(what="these two clusters of notes")
              + BRIDGE_PROMPT["format"]
              + f"CLUSTER A\n{ctx(sel['a'], sel['am'])}\n\nCLUSTER B\n{ctx(sel['b'], sel['bm'])}\n")
    try:
        if cloud:
            out, trace = _cloud_generate(model, prompt), ""
        else:
            resp = _ollama_generate(model.removeprefix("ollama:"), prompt, timeout)
            out, trace = (resp.get("response") or "").strip(), (resp.get("thinking") or "").strip()
    except Exception as e:
        return {"error": str(e)[:90]}
    if not out:
        return {"error": "empty model response"}
    res = parse_bridge(out, trace)
    res.update({"a": sel["a"], "b": sel["b"], "model": model, "dist": sel.get("dist", "—")})
    return res


# ──────────────────────────── live reflection on two notes ──────────────────
# Used by memgraph_server.py's POST /api/reflect (the viz's shift-click and
# "deepen"): the server builds the prompt from note ids, never from text the page
# sends, so the endpoint cannot be used as a generic LLM proxy.
CLOUD_MODELS = {
    "cloud:codex": "Codex (ChatGPT subscription)",
    "cloud:deepseek": "DeepSeek V4 Pro (paid API)",
}
# Notes never sent to a cloud model: any id matching this, in any store.
# Default: personal-finance notes. MEMORY_GRAPH_CLOUD_EXCLUDE replaces the pattern.
CLOUD_EXCLUDE_RE = re.compile(os.environ.get(
    "MEMORY_GRAPH_CLOUD_EXCLUDE", r"bank[-_ ]?ledger|bank[-_]statement|releve"), re.I)


def cloud_excluded(key):
    return bool(CLOUD_EXCLUDE_RE.search(key))
CLOUD_TIMEOUT = 240


def pair_prompt(nodes, a, b, deepen=False):
    n_ex = BRIDGE_PROMPT["excerpt"]

    def ctx(k):
        nd = nodes[k]
        body = re.sub(r'^---[\s\S]*?---\s*', '', nd["text"]).replace("\n", " ")
        return f'note: {nd["name"]}\n  summary: {nd["desc"]}\n  excerpt: {re.sub(r"\s+", " ", body)[:n_ex]}'

    return ((BRIDGE_PROMPT["deepen"] if deepen else "")
            + BRIDGE_PROMPT["intro"].format(what="these two notes")
            + BRIDGE_PROMPT["format"]
            + f"NOTE A\n{ctx(a)}\n\nNOTE B\n{ctx(b)}\n")


def _clean_env():
    keep = {k: v for k, v in os.environ.items()
            if k in ("HOME", "PATH", "LANG", "USER", "LOGNAME", "XDG_RUNTIME_DIR", "TERM")}
    try:   # DeepSeek key for pi, from the single key file (as `consult` does)
        for line in open(os.path.expanduser("~/.env"), encoding="utf-8"):
            k, _, v = line.strip().partition("=")
            if k.removeprefix("export ").strip() == "DEEPSEEK_API_KEY":
                keep["DEEPSEEK_API_KEY"] = v.strip().strip("\"'")
    except OSError:
        pass
    return keep


def _cloud_generate(model, prompt):
    """Text-only call to a frontier model: no tools, empty temp dir, read-only."""
    import subprocess, tempfile
    with tempfile.TemporaryDirectory(prefix="memgraph-cloud-") as td:
        if model == "cloud:codex":
            out_file = os.path.join(td, "answer.txt")
            cmd = ["codex", "exec", "--skip-git-repo-check", "--ephemeral",
                   "-s", "read-only", "-o", out_file, "-"]
        elif model == "cloud:deepseek":
            out_file = None
            cmd = ["pi", "--print", "--provider", "deepseek", "--model", "deepseek-v4-pro",
                   "--no-tools", "--no-extensions", "--no-mcp", "--no-skills", "--no-context-files"]
        else:
            raise RuntimeError(f"unknown cloud model {model}")
        try:
            p = subprocess.run(cmd, input=prompt, capture_output=True, text=True, cwd=td,
                               env=_clean_env(), timeout=CLOUD_TIMEOUT)
        except FileNotFoundError:
            raise RuntimeError(f"{cmd[0]} is not installed")
        except subprocess.TimeoutExpired:
            raise RuntimeError(f"no answer after {CLOUD_TIMEOUT}s")
        text = ""
        if out_file and os.path.exists(out_file):
            text = open(out_file, encoding="utf-8").read()
        text = (text or p.stdout).strip()
        if p.returncode != 0 and not text:
            raise RuntimeError(f"{cmd[0]} failed (rc={p.returncode}): {p.stderr.strip()[-160:]}")
        return text


def reflect_pair(nodes, a, b, model, deepen=False):
    """Ask `model` ("ollama:<name>" or a CLOUD_MODELS key) about notes a and b.
    Returns the parse_bridge() dict plus a, b, model; or {error}."""
    if a not in nodes or b not in nodes or a == b:
        return {"error": "unknown note"}
    prompt = pair_prompt(nodes, a, b, deepen)
    try:
        if model in CLOUD_MODELS:
            if cloud_excluded(a) or cloud_excluded(b):
                return {"error": "this note is never sent to a cloud model; pick a local one"}
            out, trace = _cloud_generate(model, prompt), ""
        elif model.startswith("ollama:"):
            resp = _ollama_generate(model[len("ollama:"):], prompt, timeout=300)
            out, trace = (resp.get("response") or "").strip(), (resp.get("thinking") or "").strip()
        else:
            return {"error": f"unknown model {model!r}"}
    except Exception as e:
        return {"error": str(e)[:160]}
    if not out:
        return {"error": "empty model response"}
    res = parse_bridge(out, trace)
    res.update({"a": a, "b": b, "model": model})
    return res


def list_models():
    """Models the viz can offer: installed Ollama models + available cloud CLIs."""
    import shutil
    models = []
    try:
        with urllib.request.urlopen("http://localhost:11434/api/tags", timeout=3) as r:
            tags = json.loads(r.read().decode()).get("models", [])
    except Exception:
        tags = []
    for t in sorted(tags, key=lambda t: t.get("size", 0)):
        name = t.get("name", "")
        det = t.get("details") or {}
        if "embed" in name or "bert" in (det.get("family") or ""):
            continue
        gb = t.get("size", 0) / 1e9
        params = det.get("parameter_size", "")
        pm = re.match(r'([\d.]+)\s*([BM])', params)
        billions = (float(pm.group(1)) / (1000 if pm.group(2) == "M" else 1)) if pm else gb
        if billions < 2:          # too small to judge a bridge between two notes
            continue
        slow = "very slow" if billions >= 20 else "slow" if billions >= 10 else ""
        note = ("large: slow on this laptop and may compete with the Inkling server for GPU memory"
                if billions >= 20 else "")
        models.append({"id": f"ollama:{name}", "label": f"{name} · {params or f'{gb:.1f} GB'}"
                       + (f" · {slow}" if slow else ""), "local": True, "note": note})
    for mid, label in CLOUD_MODELS.items():
        binary = "codex" if mid == "cloud:codex" else "pi"
        if shutil.which(binary):
            who = "OpenAI" if mid == "cloud:codex" else "DeepSeek"
            models.append({"id": mid, "label": "☁ " + label, "local": False,
                           "note": f"sends both notes' text to {who}"})
    return models


# ──────────────────────────── CLI (verification / hook backend) ─────────────
def analyze(memdir=None, top_gaps=5):
    """One-shot structural report as a plain dict (no LLM)."""
    g = Graph(memdir)
    bw = g.betweenness()
    bridges = sorted(bw, key=bw.get, reverse=True)[:5]
    return {
        "memdir": g.memdir,
        "nodes": len(g.nodes), "edges": len(g.edges),
        "health": g.health(),
        "orphans": g.orphans(),
        "bridges": [{"id": b, "name": g.label(b), "betweenness": round(bw[b], 3)} for b in bridges],
        "gaps": [{"a": gp["a"], "b": gp["b"], "a_name": g.label(gp["a"]), "b_name": g.label(gp["b"]),
                  "dist": gp["dist"], "inter": gp["inter"], "sizes": gp["sizes"], "score": gp["score"]}
                 for gp in g.gaps(top=top_gaps)],
        "near_duplicates": [d for d in g.near_duplicates(thr=0.55) if not d["linked"]][:5],
    }


if __name__ == "__main__":
    import sys
    print(json.dumps(analyze(), indent=2, ensure_ascii=False))
