#!/usr/bin/env python3
"""PostToolUse hook — keep the memory graph healthy at WRITE time.

Fires after a Write/Edit. If the edited file is a Claude Code auto-memory note,
it checks the just-written note against the graph and feeds anything ACTIONABLE
back to the agent (via hookSpecificOutput.additionalContext):
  • orphan — no [[wikilinks]], so it's invisible to the graph's structure
            (with the nearest notes by content as link suggestions);
  • near-duplicate — high text similarity to a note it is NOT linked to
            (a duplicate, or a missing link);
  • bridge — connects multiple clusters (good; surfaced as positive signal).

Silent and fast on every other edit: it bails on a cheap path check BEFORE
importing anything heavy, so it costs ~nothing on non-memory writes.

Register in ~/.claude/settings.json (see SKILL.md). Output contract:
  exit 0 + {"hookSpecificOutput":{"hookEventName":"PostToolUse","additionalContext":"…"}}
"""
import sys, os, json


def main():
    try:
        ev = json.load(sys.stdin)
    except Exception:
        return
    ti = ev.get("tool_input") or {}
    path = ti.get("file_path") or ""

    # ---- fast bail (no heavy imports) on anything that isn't a memory note ----
    if not path.endswith(".md"):
        return
    base = os.path.basename(path)
    if base == "MEMORY.md":
        return
    norm = path.replace("\\", "/")
    if "/.claude/" not in norm or "/projects/" not in norm or "/memory/" not in norm:
        return
    memdir = os.path.dirname(path)
    if not os.path.isdir(memdir):
        return

    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    try:
        import memgraph_core as core
        g = core.Graph(memdir)
    except Exception:
        return
    key = base[:-3]
    if key not in g.nodes:
        return

    notes = []
    deg = g.deg.get(key, 0)

    if deg == 0:
        sims = sorted(((core.cos(g.vecs[key], g.vecs[o]), o) for o in g.nodes if o != key), reverse=True)
        nearest = [o for s, o in sims[:3] if s > 0.08]
        sug = (" Nearest by content: " + ", ".join("[[%s]]" % o for o in nearest) + ".") if nearest else ""
        notes.append("ORPHAN — no [[wikilinks]], so it's invisible to the graph's structure." + sug)

    dups = [d for d in g.near_duplicates(thr=0.5) if key in (d["a"], d["b"]) and not d["linked"]]
    for d in dups[:2]:
        other = d["b"] if d["a"] == key else d["a"]
        notes.append('HIGH SIMILARITY (%.2f) to "%s" which it is NOT linked to — duplicate, or a missing [[%s]] link?'
                     % (d["cos"], g.label(other), other))

    if deg >= 2:
        comm_of = {}
        for i, c in enumerate(g.comms):
            for m in c:
                comm_of[m] = i
        nbr_comms = {comm_of.get(n) for n in g.adj[key]}
        if len(nbr_comms) >= 2:
            notes.append("BRIDGE — connects %d clusters; a connector node (good)." % len(nbr_comms))

    if not notes:
        return

    ctx = '[memory-graph] After writing "%s":\n- %s' % (g.label(key), "\n- ".join(notes))
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": ctx}}))


if __name__ == "__main__":
    main()
