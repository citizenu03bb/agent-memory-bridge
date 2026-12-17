#!/usr/bin/env python3
"""In-session orchestrator for the shelf → quorum pipeline.

The quorum skill mandates three things this tool deliberately does NOT automate:
the question must be AUDITED before firing, the SYNTHESIZER (Claude, in-session)
writes the 4-layer synthesis — no script does it — and there is NO vote. So this
tool only does the mechanical parts around those judgment steps:

  list                 show saved + queued sparks (index, sig, title, A ⇄ B,
                       and whether a verdict already exists).
  compose <sig|idx>    assemble both clusters' AUTHORITATIVE context (real note
                       text via memgraph_core) + the local model's proposed
                       bridge into a DRAFT quorum question carrying the mandatory
                       reframe clause, write it to /tmp, and print it. You then
                       AUDIT it per the quorum pre-launch checklist and run
                       the quorum command (MEMORY_GRAPH_QUORUM_CMD) on it.
  verdict <sig> <md>   store your 4-layer synthesis (a markdown file) into
                       <state>/verdicts.json keyed by sig so the viz renders it,
                       and pop the sig from the deepen queue.

State dir (core.STATE_DIR) is shared with memgraph_server.py.
"""
import sys
import os
import json
import time
import re

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import memgraph_core as core

STATE = core.STATE_DIR
QUORUM_CMD = os.environ.get("MEMORY_GRAPH_QUORUM_CMD", "~/.claude/skills/quorum/quorum.sh")


def _load(name, default):
    try:
        with open(os.path.join(STATE, name), encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def _save(name, data):
    os.makedirs(STATE, exist_ok=True)
    with open(os.path.join(STATE, name), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def entries():
    """Merged view: queued sparks first (the deepen targets), then the rest of the shelf."""
    queue = _load("deepen_queue.json", [])
    shelf = _load("saved_sparks.json", [])
    by_sig = {s.get("sig"): s for s in shelf}
    out, seen = [], set()
    for it in queue:
        merged = dict(by_sig.get(it.get("sig"), {}))
        merged.update(it)
        merged["_queued"] = True
        out.append(merged)
        seen.add(it.get("sig"))
    for s in shelf:
        if s.get("sig") not in seen:
            e = dict(s)
            e["_queued"] = False
            out.append(e)
    return out


def find(ref):
    es = entries()
    if ref.isdigit():
        i = int(ref)
        if 0 <= i < len(es):
            return es[i]
    for e in es:
        if e.get("sig") == ref:
            return e
    rl = ref.lower()
    for e in es:
        if rl in (e.get("title", "") or "").lower():
            return e
    return None


# Words that flag a note CORRECTING/SUPERSEDING something — these sentences must
# surface even when buried deep in a linked note (a correction that sits far down
# a note's body is easy to miss).
# STRONG correction signals (a note explicitly overturning a prior claim) rank
# above weaker/noisier ones so the real supersession surfaces first — e.g. a
# "MAJOR FINDING — X, not Y" must beat an incidental "actually" elsewhere.
STRONG_RE = re.compile(
    r'(supersed|invalidat|overturn|no longer|incorrect|corrected|major finding|not raw|'
    r'instead of|deprecat|\breplaces?\b|was wrong|\bFALSIFIED\b|turns out|still applies)', re.I)
SUPERSEDE_RE = re.compile(
    STRONG_RE.pattern[:-1] + r'|revis|\bRESOLVED\b|\bUPDATE[:D])', re.I)


def _flat(text):
    return re.sub(r'\s+', ' ', re.sub(r'^---[\s\S]*?---\s*', '', text)).strip()


def _excerpt(text, head=420, hot_max=3):
    """Head excerpt + correction/supersession sentences from anywhere in the body
    (strong signals first), so a linked note that REVISES an anchor surfaces that
    revision even when it's buried deep — not just the first few hundred chars."""
    body = _flat(text)
    out = body[:head]
    hot = [s.strip() for s in re.split(r'(?<=[.!?])\s+', body)
           if SUPERSEDE_RE.search(s) and s.strip() and s.strip() not in out]
    hot.sort(key=lambda s: 0 if STRONG_RE.search(s) else 1)   # strong signals first
    if hot:
        out += "  [revision signals: " + " … ".join(s[:240] for s in hot[:hot_max]) + "]"
    return out


def anchor_block(g, anchor):
    if anchor not in g.nodes:
        return "(note %r not found in the current graph)" % anchor
    nd = g.nodes[anchor]
    links = sorted(g.adj.get(anchor, ()), key=lambda m: -g.deg.get(m, 0))
    return ("anchor note: %s\n  summary: %s\n  excerpt: %s\n  it links to: %s"
            % (nd["name"], nd["desc"], _flat(nd["text"])[:600],
               ", ".join(g.nodes[m]["name"] for m in links) or "(none)"))


def linked_context(g, anchors, cap=10):
    """1-hop wikilink neighbours of EITHER anchor (minus the anchors), with
    summaries + supersession-aware excerpts. These may correct or supersede the
    anchors — the audit must see them, not just the two anchor notes."""
    seen = set(anchors)
    order = []
    for anc in anchors:
        for m in sorted(g.adj.get(anc, ()), key=lambda x: -g.deg.get(x, 0)):
            if m in g.nodes and m not in seen:
                seen.add(m); order.append((m, anc))
    if not order:
        return "(neither anchor links to any other note.)"
    blocks = []
    for m, via in order[:cap]:
        nd = g.nodes[m]
        blocks.append("- %s  (linked from: %s)\n    summary: %s\n    excerpt: %s"
                      % (nd["name"], g.nodes[via]["name"], nd["desc"], _excerpt(nd["text"])))
    return "\n".join(blocks)


def compose(ref):
    e = find(ref)
    if not e:
        print("no spark matches %r (try: memgraph_deepen.py list)" % ref, file=sys.stderr)
        sys.exit(1)
    g = core.Graph()
    a, b = e.get("a"), e.get("b")
    q = (
        "A frontier quorum is being asked to judge and sharpen a speculative bridge in a research "
        "knowledge graph. A SMALL LOCAL MODEL proposed a connection between two distant clusters of its "
        "notes. Treat the proposal as a PROVOCATION, not a given — it may be a genuine insight or "
        "seductive-but-empty pattern-matching.\n\n"
        "=== CLUSTER A ===\n" + anchor_block(g, a) + "\n\n"
        "=== CLUSTER B ===\n" + anchor_block(g, b) + "\n\n"
        "=== LINKED CONTEXT (notes A and B reference — these may CORRECT or SUPERSEDE claims above; "
        "treat them as authoritative over the anchors) ===\n" + linked_context(g, [a, b]) + "\n\n"
        "=== THE LOCAL MODEL'S PROPOSED BRIDGE (provocation, not a premise) ===\n"
        "title: " + (e.get("title") or "") + "\n"
        "idea: " + (e.get("idea") or "") + "\n"
        + (("rationale it gave: " + e["why"] + "\n") if e.get("why") else "") +
        "\n=== YOUR TASK ===\n"
        "1. Is this a GENUINE, non-obvious, actionable bridge, or apophenia (a connection that sounds "
        "profound but does no work)? Say which, and why, concretely.\n"
        "2. If a real bridge exists here, state its SHARPEST form — ideally a concrete experiment, "
        "artifact, or decision that only exists at the intersection of A and B.\n"
        "3. REFRAME CHECK (answer even if it undercuts the premise): what implicit assumption in treating "
        "A and B as bridgeable should be challenged? Is there a better pairing for either side, or is the "
        "gap between them real and worth preserving rather than closing?\n\n"
        "If the LINKED CONTEXT contradicts or supersedes a premise in A or B, say so explicitly.\n"
        "Do not converge for the sake of agreement. If you reject the premise, say so plainly and explain.\n"
    )
    short = re.sub(r'[^a-z0-9]+', '-', (e.get("title") or "bridge").lower())[:32].strip('-') or "bridge"
    import tempfile
    path = os.path.join(tempfile.gettempdir(), "quorum-bridge-%s.txt" % short)
    with open(path, "w", encoding="utf-8") as f:
        f.write(q)
    print("SIG:", e.get("sig"))
    print("DRAFT question ->", path)
    print("=" * 70)
    print(q)
    print("=" * 70)
    print("NEXT (you, the synthesizer): AUDIT this per the quorum pre-launch checklist")
    print("(verify the cluster terms against the real notes; keep the reframe clause), then:")
    print("  " + QUORUM_CMD, path)
    print("read the 3 outputs, write the 4-layer synthesis to a .md, then:")
    print("  memgraph_deepen.py verdict %r <synthesis.md>" % (e.get("sig"),))


def verdict(sig, mdfile, models=None):
    if not os.path.exists(mdfile):
        print("no such synthesis file:", mdfile, file=sys.stderr)
        sys.exit(1)
    with open(mdfile, encoding="utf-8") as f:
        syn = f.read()
    e = find(sig)
    rsig = e.get("sig") if e else sig
    V = _load("verdicts.json", {})
    V[rsig] = {"synthesis": syn,
               "models": models or "Gemini · Codex/GPT · DeepSeek",
               "ts": int(time.time() * 1000)}
    _save("verdicts.json", V)
    queue = [x for x in _load("deepen_queue.json", []) if x.get("sig") != rsig]
    _save("deepen_queue.json", queue)
    print("stored verdict for sig:", rsig)
    print("deepen queue now holds:", len(queue))


def listing():
    es = entries()
    if not es:
        print("(shelf empty — no saved sparks yet; save some in the viz, ⚖ to quorum to queue)")
        return
    g = core.Graph()
    V = _load("verdicts.json", {})
    for i, e in enumerate(es):
        flag = "QUEUED" if e.get("_queued") else "saved "
        v = " [⚖ verdict ready]" if e.get("sig") in V else ""
        an = g.label(e.get("a")) if e.get("a") in g.nodes else e.get("a")
        bn = g.label(e.get("b")) if e.get("b") in g.nodes else e.get("b")
        print("[%d] (%s)%s %s" % (i, flag, v, e.get("title", "")))
        print("      %s  ⇄  %s" % (an, bn))
        print("      sig: %s" % e.get("sig"))


USAGE = "usage: memgraph_deepen.py {list | compose <sig|idx> | verdict <sig> <md-file> [models]}"


def main():
    if len(sys.argv) < 2:
        print(USAGE); sys.exit(1)
    cmd = sys.argv[1]
    if cmd == "list":
        listing()
    elif cmd == "compose":
        if len(sys.argv) < 3:
            print(USAGE); sys.exit(1)
        compose(sys.argv[2])
    elif cmd == "verdict":
        if len(sys.argv) < 4:
            print(USAGE); sys.exit(1)
        verdict(sys.argv[2], sys.argv[3], sys.argv[4] if len(sys.argv) > 4 else None)
    else:
        print(USAGE); sys.exit(1)


if __name__ == "__main__":
    main()
