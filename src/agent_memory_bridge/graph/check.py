"""Write-time check: keep the memory graph healthy as notes are written.

`check(target)` looks at one note (a path or a qualified id) against the whole
graph and reports what is actionable:
  - orphan: no links, so it is invisible to the graph's structure (with the
    nearest notes by content as link suggestions);
  - near-duplicates: high text similarity to notes it is NOT linked to;
  - bridge: it connects several clusters (good);
  - dead links: [[targets]] that resolve to no note (reported, never removed).

`is_memory_path(path)` is a cheap test with no heavy work, so adapters (the
Claude Code hook, record_memory) can bail out fast on every other file.
"""
import json
import os
import re


def _memory_roots():
    from agent_memory_bridge.config import (get_claude_projects_dir, get_codex_memory_dir,
                                            get_neutral_notes_dir)
    return [str(get_claude_projects_dir()), str(get_codex_memory_dir()), str(get_neutral_notes_dir())]


def is_memory_path(path):
    """True when `path` is a note in one of the federated stores (no graph work)."""
    if not path or not path.endswith(".md") or os.path.basename(path) in ("MEMORY.md", "INDEX.md"):
        return False
    real = os.path.realpath(path)
    for root in _memory_roots():
        root = os.path.realpath(root)
        if real.startswith(root + os.sep):
            if root.endswith(os.sep + "projects") or os.path.basename(root) == "projects":
                return os.path.basename(os.path.dirname(real)) == "memory"
            return True
    return False


def _resolve_target(g, target):
    if target in g.nodes:
        return target
    real = os.path.realpath(os.path.expanduser(target))
    for key, path in g.paths.items():
        if os.path.realpath(path) == real:
            return key
    return None


def check(target, graph=None):
    """Report for one note. Returns {} when the target is not a known note."""
    from . import core
    g = graph or core.Graph()
    key = _resolve_target(g, target)
    if key is None:
        return {}
    deg = g.deg.get(key, 0)
    rep = {"id": key, "name": g.label(key), "degree": deg,
           "orphan": False, "suggestions": [], "near_duplicates": [],
           "bridge_clusters": 0, "dead_links": list(g.dead_links.get(key, []))}

    if core.linkable(g.nodes[key]):
        rep["orphan"] = deg == 0
        sims = sorted(((core.cos(g.vecs[key], g.vecs[o]), o) for o in g.nodes if o != key and o not in g.adj[key]), reverse=True)
        rep["suggestions"] = [{"id": o, "name": g.label(o), "cos": round(s, 2)} for s, o in sims[:3] if s > 0.08]

    for d in g.near_duplicates(thr=0.5):
        if key in (d["a"], d["b"]) and not d["linked"]:
            other = d["b"] if d["a"] == key else d["a"]
            rep["near_duplicates"].append({"id": other, "name": g.label(other), "cos": d["cos"]})
    rep["near_duplicates"] = rep["near_duplicates"][:2]

    if deg >= 2:
        comm_of = {m: i for i, c in enumerate(g.comms) for m in c}
        rep["bridge_clusters"] = len({comm_of.get(n) for n in g.adj[key]})
        if rep["bridge_clusters"] < 2:
            rep["bridge_clusters"] = 0
    return rep


def actionable(rep):
    return bool(rep) and bool(rep["orphan"] or rep["suggestions"] or rep["near_duplicates"] or rep["bridge_clusters"]
                              or rep["dead_links"])


def as_text(rep):
    if not actionable(rep):
        return ""
    lines = []
    if rep["orphan"]:
        lines.append("ORPHAN: no links, so it is invisible to the graph's structure.")
    if rep["suggestions"]:
        sug = ", ".join("[[%s]]" % s["id"] for s in rep["suggestions"])
        lines.append("Compare with " + sug + ". Similarity alone does not establish a correction or conflict.")
    for d in rep["near_duplicates"]:
        lines.append('HIGH SIMILARITY (%.2f) to "%s", not linked: a duplicate, or a missing [[%s]] link?'
                     % (d["cos"], d["name"], d["id"]))
    if rep["bridge_clusters"]:
        lines.append("BRIDGE: connects %d clusters (good)." % rep["bridge_clusters"])
    if rep["dead_links"]:
        lines.append("DEAD LINKS: " + ", ".join("[[%s]]" % t for t in rep["dead_links"])
                     + " resolve to no note.")
    return '[memory-graph] After writing "%s":\n- %s' % (rep["name"], "\n- ".join(lines))


def report_text(rep):
    """One block for a record_memory result: the actionable report, or why it was skipped."""
    if not rep:
        return ""
    if rep.get("skipped"):
        return "[memory-graph] " + rep["skipped"]
    return as_text(rep)


def claude_hook(stdin_text):
    """Claude Code PostToolUse adapter: event JSON in, hookSpecificOutput out ("" = silent)."""
    try:
        ev = json.loads(stdin_text or "{}")
    except ValueError:
        return ""
    path = (ev.get("tool_input") or {}).get("file_path") or ""
    if not is_memory_path(path):
        return ""
    try:
        text = as_text(check(path))
    except Exception:
        return ""
    if not text:
        return ""
    return json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": text}})


def check_with_timeout(target, timeout=2.0):
    """check() in a daemon thread: never raises, never waits past `timeout`.

    Returns the report, {} when the target is not a note, or {"skipped": why}."""
    import threading
    box = {}

    def work():
        try:
            box["rep"] = check(target)
        except Exception as e:          # the write already happened; only report
            box["err"] = str(e)[:160]

    t = threading.Thread(target=work, daemon=True)
    t.start()
    t.join(timeout)
    if t.is_alive():
        return {"skipped": f"graph check took longer than {timeout:g}s"}
    if "err" in box:
        return {"skipped": "graph check failed: " + box["err"]}
    return box.get("rep", {})


_ID_RE = re.compile(r"^[a-z]+:")


def looks_like_id(s):
    return bool(_ID_RE.match(s)) and not os.path.exists(s)
