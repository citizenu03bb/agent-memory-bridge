#!/usr/bin/env python3
"""Shared analysis core for the memory-graph tools.

This is the foundation the three consumers sit on top of:
  - build.py   (the interactive viz: stats + spark target)
  - the MCP server (agent_memory_bridge.mcp_server: agents query the structure)
  - check.py   (write-time self-maintenance)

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
import os, re, json, math, random, collections, urllib.request, urllib.parse, urllib.error
import unicodedata


# ──────────────────────────── paths + catalog ───────────────────────────────
def norm(s):
    return re.sub(r'[_\s]+', '-', s.strip().lower())


def _xdg(var, default):
    return os.path.expanduser(os.environ.get(var) or default)


def state_dir():
    """Runtime state (saved sparks, quorum queue + verdicts, last build)."""
    return os.path.expanduser(os.environ.get("MEMORY_GRAPH_STATE_DIR") or os.path.join(
        _xdg("XDG_STATE_HOME", "~/.local/state"), "agent-memory-bridge", "memory-graph"))


def out_dir():
    """Where the page is written (it inlines every note's text: local viewing only)."""
    return os.path.join(_xdg("XDG_DATA_HOME", "~/.local/share"), "agent-memory-bridge")


def out_html():
    return os.path.join(out_dir(), "memory_graph.html")


# Codex aggregates: the session summaries carry the same content as separate notes.
CODEX_GLOBALS = {"codex:MEMORY", "codex:memory_summary"}
FEDERATED_SKIP = CODEX_GLOBALS | {"codex:raw_memories"}


def graph_title():
    from . import config
    return os.environ.get("MEMORY_GRAPH_TITLE") or config.load().get("title") or "Agent memory"


def spark_models():
    """Model names to try, in order, for the build-time spark ([] = off, the default)."""
    from . import config
    if os.environ.get("MEMORY_GRAPH_NO_SPARK"):
        return []
    if os.environ.get("MEMORY_GRAPH_MODEL"):
        return [os.environ["MEMORY_GRAPH_MODEL"]]
    return list(config.load()["spark"])


def reflect_models():
    """Model names offered in the page's live-reflection menu, default first."""
    from . import config
    return list(config.load()["reflect"])


def quorum_command():
    from . import config
    return (os.environ.get("MEMORY_GRAPH_QUORUM_CMD") or config.load().get("quorum_command")
            or "<your quorum command>")


def linkable(node):
    """Whether orphans are counted for this note: stores written by agents that
    link (Claude Code memory, the neutral store). Codex summaries are generated."""
    return node.get("store") in ("claude", "shared")


def federated_catalog():
    """[(qualified_id, path)] from the bridge's build_catalog(), one id per file."""
    from agent_memory_bridge.core import build_catalog
    seen, out = set(), []
    for qid, path in build_catalog().items():
        real = os.path.realpath(path)
        if real in seen:            # the bridge also lists short aliases of project dirs
            continue
        seen.add(real)
        out.append((qid, str(path)))
    return out


def _fm(txt, key):
    m = re.search(rf'^{key}:\s*(.+)$', txt, re.M)
    return m.group(1).strip().strip("'\"") if m else ""


def _claude_note(key, txt, scope, label=None):
    m = re.search(r'^\s*type:\s*(\w+)', txt, re.M)
    return dict(id=key, type=(m.group(1) if m else "project"), store="claude", scope=scope,
                name=_fm(txt, "name") or key.rsplit("/", 1)[-1], desc=_fm(txt, "description"),
                label=label or key.replace("_", " "), text=txt)


def note_from(qid, txt):
    """Graph node for one catalog note, whatever its store."""
    store, _, rest = qid.partition(":")
    if store == "claude":
        proj, _, slug = rest.partition("/")
        short = re.sub(r'^Projects-', '', proj)
        label = slug.replace("_", " ") if proj == "global" else f"{slug.replace('_', ' ')} · {short}"
        return _claude_note(qid, txt, proj, label=label)
    if store == "codex":
        slug = rest.rsplit("/", 1)[-1]
        head = re.search(r'^#\s+(.+)$', txt, re.M)
        title = head.group(1).strip() if head else slug
        nice = re.sub(r'^\d{4}-\d\d-\d\dT[\d-]+-\w{4}-', '', slug).replace("_", " ")
        return dict(id=qid, type="codex", store="codex", scope="codex", name=nice,
                    desc=title[:220], label=nice, text=txt)
    title = re.sub(r'\s+', ' ', _fm(txt, "title")) or rest
    body = re.sub(r'^---[\s\S]*?---\s*', '', txt).strip().split("\n", 1)[0]
    nice = re.sub(r'^\d{4}-\d\d-\d\d-', '', rest)
    nice = re.sub(r'-[0-9a-f]{8}$', '', nice).replace("-", " ")
    return dict(id=qid, type="shared", store="shared", scope="neutral", name=title,
                desc=body[:220], label=nice[:60], text=txt)


def load_notes(source=None, paths=None, *, strict=False, codex_globals=False):
    """{id: node} and {id: [raw link targets]}, ids as the bridge's catalog gives them.

    source "all" (default): every store; "claude": the home Claude Code memory only."""
    source = source or os.environ.get("MEMORY_GRAPH_SOURCE", "all")
    nodes, raw = {}, {}
    for qid, path in federated_catalog():
        if not (codex_globals and qid in CODEX_GLOBALS) and (
                qid in FEDERATED_SKIP or os.path.basename(path) == "MEMORY.md"):
            continue
        if source == "claude" and not qid.startswith("claude:global/"):
            continue
        try:
            with open(path, encoding="utf-8") as stream:
                txt = stream.read()
        except (OSError, UnicodeError) as exc:
            if strict:
                raise ValueError(f"Cannot check pins and critical links: unreadable note {qid}") from exc
            continue
        nodes[qid] = note_from(qid, txt)
        if paths is not None:
            paths[qid] = path
    for key, d in nodes.items():
        raw[key] = wikilinks(d["text"])
    return nodes, raw


_CODE_RE = re.compile(r"```[\s\S]*?```|`[^`\n]*`")


def wikilinks(text):
    """[[link]] targets written in a note, ignoring code spans and fenced blocks."""
    return re.findall(r'\[\[([A-Za-z0-9_./:-]+)\]\]', _CODE_RE.sub(" ", text))


def file_links(nodes, edges, directed, dead=None, *, records=None):
    """Merge links.jsonl into the edge sets. Returns {(src, dst): reason}."""
    from .links import active_links
    reasons = {}
    if records is None:
        records = active_links()
    for (src, dst), rec in records.items():
        if src in nodes and dst in nodes:
            edges.add(tuple(sorted((src, dst))))
            directed.add((src, dst))
            if rec["relation"] == "contradicts":
                directed.add((dst, src))
            reasons[(src, dst)] = rec.get("reason", "")
        elif src in nodes and dead is not None:
            dead.setdefault(src, []).append(dst)
    return reasons


def link_edges(nodes, raw, dead=None):
    """(undirected, directed) edge sets from [[wikilinks]]. A link resolves in its
    note's own scope first, then in claude:global, then in neutral. A full id matches exactly."""
    by_scope = {}
    for key, d in nodes.items():
        by_scope.setdefault(d.get("scope", "global"), {})
    alias = {}
    for key, d in nodes.items():
        sc = alias.setdefault(d.get("scope", "global"), {})
        stem = key.rsplit("/", 1)[-1]
        sc[norm(stem)] = key
        sc.setdefault(norm(d["name"]), key)

    def resolve(tgt, scope):
        if ":" in tgt:                              # a full id: exact match only
            return tgt if tgt in nodes else None
        n = norm(tgt)
        order = list(dict.fromkeys((scope, "global", "neutral")))
        for sc in order:
            amap = alias.get(sc, {})
            if n in amap:
                return amap[n]
        best = None
        for sc in order:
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
            dst = resolve(t, nodes[src].get("scope", "global"))
            if dst and dst != src:
                und.add(tuple(sorted((src, dst))))
                dirs.add((src, dst))
            elif dst is None and dead is not None:
                dead.setdefault(src, []).append(t)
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

    def __init__(self, source=None, *, strict=False, codex_globals=False):
        self.source = source or os.environ.get("MEMORY_GRAPH_SOURCE", "all")
        self.nodes = {}            # key -> {id,type,store,scope,name,desc,label,text}
        self.raw_links = {}        # key -> [link targets, as written]
        self.paths = {}            # key -> file path
        self.dead_links = {}       # key -> [link targets that resolve to no note]
        self.edges = set()         # undirected, sorted tuples (springs, degree, communities)
        self.directed = set()      # (src, dst) — src references dst
        self.adj = {}              # key -> set(undirected neighbours)
        self.deg = {}
        self.indeg = {}
        self.outdeg = {}
        self._vecs = None          # TF-IDF vectors (lazy)
        self._comms = None         # communities (lazy)
        self._parse(strict=strict, codex_globals=codex_globals)

    def _parse(self, *, strict=False, codex_globals=False):
        self.nodes, self.raw_links = load_notes(
            self.source, self.paths, strict=strict, codex_globals=codex_globals)
        self.edges, self.directed = link_edges(self.nodes, self.raw_links, self.dead_links)
        from .critical import CriticalIndex
        from .links import active_links
        records = active_links()
        self.critical = CriticalIndex(self.nodes, records)
        self.link_reasons = file_links(self.nodes, self.edges, self.directed, self.dead_links, records=records)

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
        return sorted(k for k in self.nodes if self.deg[k] == 0 and linkable(self.nodes[k]))

    def label(self, key):
        return self.nodes[key]["name"] if key in self.nodes else key


# ──────────────────────────── TF-IDF (semantic distance) ────────────────────
_STOP = set((
    "the a an and or of to in on for with is are was were be been being this that these those "
    "it its as at by from into over under not no nor but if then else than so such can could may might "
    "will would should we our you your they them their about which who what when where why how all any "
    "both each more most other some only own same too very via per vs etc une des les pour avec sur dans "
    "est sont was now into out off don can't doesn won").split())


# Common short technical terms would otherwise be lost with French articles.
_SHORT = frozenset("ai ia tv ip db os ui pc vm io ci cd id ml go js py pr".split())
_FR_STOP = frozenset("aux ces cette dans elle elles est etre leur leurs lui mais mes mon nos nous "
                     "ont par pour que quel quelle quels quelles qui ses sont "
                     "sur une vos votre vous".split())


def _fold(text):
    text = text.casefold().replace("œ", "oe").replace("æ", "ae")
    return "".join(c for c in unicodedata.normalize("NFD", text) if not unicodedata.combining(c))


def _tokens(text):
    """Use the same accent-insensitive terms for both notes and queries."""
    text = re.sub(r'`[^`]*`', ' ', text)
    text = re.sub(r'\[\[[\w-]+\]\]', ' ', text)
    return [t for t in re.findall(r'[^\W\d_]\w*', _fold(text))
            if (len(t) >= 3 or t in _SHORT) and t not in _STOP and t not in _FR_STOP]


def tfidf(docs, *, tokenize=_tokens):
    tf = {k: collections.Counter(tokenize(t)) for k, t in docs.items()}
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
    idea = field("IDEA", "WHY|RATING")[:320]
    if (verdict.startswith("NONE") or re.match(r'\s*NONE\b', out, re.I) or title.upper() == "NONE"):
        reason = field("REASON", "VERDICT|TITLE|IDEA|WHY|RATING")[:320]
        return {"none": True, "reason": reason, "trace": re.sub(r'\s+', ' ', trace)[:2200]}
    if not (title and idea):
        # A bridge needs at least a title and an idea; anything else is not a bridge.
        return {"none": True, "reason": "the model's answer was not in the expected format",
                "malformed": True, "trace": re.sub(r'\s+', ' ', trace)[:2200]}
    return {"title": title,
            "idea": idea,
            "why": field("WHY", "RATING")[:320],
            "rating": (re.search(r'RATING:\s*([1-5])', out) or [None, "?"])[1],
            "trace": re.sub(r'\s+', ' ', trace)[:2200]}


def _post_json(url, body, headers, timeout):
    req = urllib.request.Request(url, data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json", **headers})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        detail = e.read().decode(errors="replace")
        raise RuntimeError(f"HTTP {e.code}: {detail[:120]}") from e


def _ollama_generate(prov, m, prompt, timeout):
    think = bool(m.get("think", True))
    body = {"model": m["model"], "prompt": prompt, "stream": False, "think": think,
            # think:true spends num_predict on reasoning first, then the answer;
            # too small a budget lets a long trace starve the answer lines.
            "options": {"temperature": BRIDGE_PROMPT["temperature"],
                        "num_predict": BRIDGE_PROMPT["num_predict"]}}
    url = prov["url"].rstrip("/") + "/api/generate"
    try:
        resp = _post_json(url, body, {}, timeout)
    except RuntimeError as e:
        if think and "think" in str(e).lower():           # model without thinking support
            body["think"] = False
            resp = _post_json(url, body, {}, timeout)
        else:
            raise
    return (resp.get("response") or "").strip(), (resp.get("thinking") or "").strip()


def _api_key(prov):
    """The provider's API key, or None. Held in memory for one request only."""
    cmd = prov.get("api_key_cmd")
    if cmd:
        import subprocess
        try:
            p = subprocess.run(cmd, capture_output=True, text=True, timeout=15, stdin=subprocess.DEVNULL)
        except FileNotFoundError:
            raise RuntimeError(f"api_key_cmd: {cmd[0]} is not installed")
        except subprocess.TimeoutExpired:
            raise RuntimeError("api_key_cmd did not answer within 15s (keyring locked?)")
        key = p.stdout.strip()
        if p.returncode != 0 or not key:
            # never echo stdout: it may hold part of a secret
            raise RuntimeError(f"api_key_cmd returned no key (rc={p.returncode})")
        return key
    env = prov.get("api_key_env")
    if env:
        key = os.environ.get(env)
        if not key:
            raise RuntimeError(f"environment variable {env} is not set")
        return key
    return None


def _openai_generate(prov, m, prompt, timeout):
    headers = {}
    key = _api_key(prov)
    if key:
        headers["Authorization"] = "Bearer " + key
    body = {"model": m["model"], "messages": [{"role": "user", "content": prompt}],
            "temperature": BRIDGE_PROMPT["temperature"]}
    resp = _post_json(prov["base_url"].rstrip("/") + "/chat/completions", body, headers, timeout)
    msg = ((resp.get("choices") or [{}])[0].get("message") or {})
    return (msg.get("content") or "").strip(), (msg.get("reasoning_content") or "").strip()


def _clean_env(keys=()):
    keep = {k: v for k, v in os.environ.items()
            if k in ("HOME", "PATH", "LANG", "USER", "LOGNAME", "XDG_RUNTIME_DIR", "TERM") or k in keys}
    return keep


def _cli_generate(prov, m, prompt, timeout):
    """Text-only call through a CLI: empty temp dir, minimal environment, prompt on stdin."""
    import subprocess, tempfile
    with tempfile.TemporaryDirectory(prefix="memgraph-cli-") as td:
        out_file = os.path.join(td, "answer.txt")
        cmd = [str(c).replace("{output_file}", out_file).replace("{model}", m.get("model") or "")
               for c in prov["command"]]
        try:
            p = subprocess.run(cmd, input=prompt, capture_output=True, text=True, cwd=td,
                               env=_clean_env(prov.get("env_keys") or ()), timeout=timeout)
        except FileNotFoundError:
            raise RuntimeError(f"{cmd[0]} is not installed")
        except subprocess.TimeoutExpired:
            raise RuntimeError(f"no answer after {timeout}s")
        text = ""
        if os.path.exists(out_file):
            text = open(out_file, encoding="utf-8").read()
        text = (text or p.stdout).strip()
        if p.returncode != 0 and not text:
            raise RuntimeError(f"{cmd[0]} failed (rc={p.returncode}): {p.stderr.strip()[-160:]}")
        return text, ""


def generate(name, prompt, timeout=240):
    """(answer, trace) from the configured model `name`."""
    from . import config
    m, prov = config.model(name)
    fn = {"ollama": _ollama_generate, "openai": _openai_generate, "cli": _cli_generate}[prov["type"]]
    return fn(prov, m, prompt, timeout)


def is_cloud(name):
    from . import config
    try:
        return not config.model(name)[0]["local"]
    except config.ConfigError:
        return True


def cloud_excluded(key):
    from . import config
    pattern = os.environ.get("MEMORY_GRAPH_CLOUD_EXCLUDE") or config.load()["cloud_exclude"]
    return bool(re.search(pattern, key, re.I))


def suggest_bridge(nodes, sel, model=None, timeout=180, force=False):
    """Ask a model whether a genuine bridge exists between two distant clusters.

    A PROVOCATION, never an asserted link: callers display it, never write it.
    Returns {a,b,title,idea,why,trace,rating,model,dist}, or {a,b,none,reason,...}
    when the model finds no genuine bridge, or {error}, or None (spark off).
    `sel` is a gap dict with a, b (anchors) and am, bm (members)."""
    if not sel or (os.environ.get("MEMORY_GRAPH_NO_SPARK") and not force):
        return None
    model = model or next(iter(spark_models()), None)
    if not model:
        return None
    cloud = is_cloud(model)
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
        out, trace = generate(model, prompt, timeout)
    except Exception as e:
        return {"error": str(e)[:120]}
    if not out:
        return {"error": "empty model response"}
    res = parse_bridge(out, trace)
    res.update({"a": sel["a"], "b": sel["b"], "model": model, "dist": sel.get("dist", "—")})
    return res


# ──────────────────────────── live reflection on two notes ──────────────────
# Used by the graph server's POST /api/reflect (the page's shift-click and
# "deepen"): the server builds the prompt from note ids, never from text the page
# sends, and only configured reflect models are accepted, so the endpoint cannot
# be used as a generic LLM proxy.
def pair_prompt(nodes, a, b, deepen=False):
    n_ex = BRIDGE_PROMPT["excerpt"]

    def ctx(k):
        nd = nodes[k]
        body = re.sub(r'^---[\s\S]*?---\s*', '', nd["text"]).replace("\n", " ")
        excerpt = re.sub(r"\s+", " ", body)[:n_ex]   # outside the f-string: Python < 3.12
        return f'note: {nd["name"]}\n  summary: {nd["desc"]}\n  excerpt: {excerpt}'

    return ((BRIDGE_PROMPT["deepen"] if deepen else "")
            + BRIDGE_PROMPT["intro"].format(what="these two notes")
            + BRIDGE_PROMPT["format"]
            + f"NOTE A\n{ctx(a)}\n\nNOTE B\n{ctx(b)}\n")


def reflect_pair(nodes, a, b, model, deepen=False):
    """Ask a configured reflect model about notes a and b.
    Returns the parse_bridge() dict plus a, b, model; or {error}."""
    if a not in nodes or b not in nodes or a == b:
        return {"error": "unknown note"}
    if model not in reflect_models():
        return {"error": f"model {model!r} is not in the reflect list of graph.yaml"}
    if is_cloud(model) and (cloud_excluded(a) or cloud_excluded(b)):
        return {"error": "this note is never sent to a cloud model; pick a local one"}
    try:
        out, trace = generate(model, pair_prompt(nodes, a, b, deepen), timeout=300)
    except Exception as e:
        return {"error": str(e)[:160]}
    if not out:
        return {"error": "empty model response"}
    res = parse_bridge(out, trace)
    res.update({"a": a, "b": b, "model": model})
    return res


def model_status(name):
    """{id, label, local, roles, reachable, note} for one configured model (no generation)."""
    import shutil
    from . import config
    cfg = config.load()
    m, prov = config.model(name)
    roles = [r for r in ("spark", "reflect") if name in cfg[r]]
    reach, why = False, ""
    if prov["type"] == "ollama":
        try:
            with urllib.request.urlopen(prov["url"].rstrip("/") + "/api/tags", timeout=3) as r:
                tags = {t.get("name") for t in json.loads(r.read().decode()).get("models", [])}
            reach = m["model"] in tags or (m["model"] + ":latest") in tags
            why = "" if reach else f"{m['model']} is not pulled in Ollama"
        except Exception:
            why = "Ollama does not answer at " + prov["url"]
    elif prov["type"] == "openai":
        env, kcmd = prov.get("api_key_env"), prov.get("api_key_cmd")
        if kcmd:   # not run here: listing models never fetches a secret
            reach = bool(shutil.which(kcmd[0]))
            why = "" if reach else f"api_key_cmd: {kcmd[0]} is not installed"
        else:
            reach = not env or bool(os.environ.get(env))
            why = "" if reach else f"{env} is not set"
    else:
        reach = bool(shutil.which(prov["command"][0]))
        why = "" if reach else f"{prov['command'][0]} is not installed"
    host = urllib.parse.urlparse(prov.get("url") or prov.get("base_url") or "").hostname
    note = ("" if m["local"] else
            "cloud: sends note text " + (f"to {host}" if host else f"through {prov['command'][0]}"))
    return {"id": name, "label": ("" if m["local"] else "☁ ") + m.get("label", name),
            "local": m["local"], "roles": roles, "reachable": reach,
            "note": "; ".join(x for x in (note, why) if x)}


def list_models():
    """The page's live-reflection menu: configured reflect models, default first."""
    out = []
    for name in reflect_models():
        try:
            out.append(model_status(name))
        except Exception as e:
            out.append({"id": name, "label": name, "local": False, "reachable": False, "note": str(e)[:120]})
    return out


# ──────────────────────────── CLI (verification / hook backend) ─────────────
def analyze(top_gaps=5):
    """One-shot structural report as a plain dict (no LLM)."""
    g = Graph()
    bw = g.betweenness()
    bridges = sorted(bw, key=bw.get, reverse=True)[:5]
    return {
        "source": g.source,
        "nodes": len(g.nodes), "edges": len(g.edges),
        "health": g.health(),
        "orphans": g.orphans(),
        "bridges": [{"id": b, "name": g.label(b), "betweenness": round(bw[b], 3)} for b in bridges],
        "gaps": [{"a": gp["a"], "b": gp["b"], "a_name": g.label(gp["a"]), "b_name": g.label(gp["b"]),
                  "dist": gp["dist"], "inter": gp["inter"], "sizes": gp["sizes"], "score": gp["score"]}
                 for gp in g.gaps(top=top_gaps)],
        "near_duplicates": [d for d in g.near_duplicates(thr=0.55) if not d["linked"]][:5],
    }
