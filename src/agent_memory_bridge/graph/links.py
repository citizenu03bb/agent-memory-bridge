"""Explicit links between memories, for every agent.

Native stores (Claude Code, Codex) stay read-only, so a link an agent wants to
assert goes to an append-only log next to the neutral store:

    $XDG_DATA_HOME/agent-memory/links.jsonl
    {"op": "link"|"unlink", "src": id, "dst": id, "reason": str, "agent": str, "ts": iso}

The current set of links is the replay of that log (the last op on a pair
wins). Every link needs a reason and two ids that exist in the catalog;
nothing here is ever written automatically: similarity and the spark only
suggest.
"""
import json
import os
from datetime import datetime
from typing import Dict, List, Optional, Tuple

RELATIONS = ("related", "supersedes", "contradicts")
MAX_REASON = 500


def links_path():
    from agent_memory_bridge.config import get_neutral_memory_dir
    return get_neutral_memory_dir() / "links.jsonl"


def canonical_ids() -> Dict[str, str]:
    """{any catalog id (aliases included): canonical id}, canonical = first id per file."""
    from agent_memory_bridge.core import build_catalog
    by_real, out = {}, {}
    for qid, path in build_catalog().items():
        real = os.path.realpath(path)
        canon = by_real.setdefault(real, qid)
        out[qid] = canon
    return out


def canonical(note_id: str, ids: Optional[Dict[str, str]] = None) -> str:
    ids = canonical_ids() if ids is None else ids
    note_id = (note_id or "").strip()
    if note_id not in ids:
        raise ValueError(f"Unknown memory id '{note_id}'. Use a qualified id from `agent-memory-bridge list`, "
                         "e.g. claude:global/<slug>, codex:rollout/<name> or neutral:<slug>.")
    return ids[note_id]


def committed_lines(path) -> List[str]:
    """Lines ended by a newline. An unterminated tail is an unfinished or torn
    append: it was never acknowledged, so readers ignore it and the next
    writer sets it aside (see _set_aside_torn_tail)."""
    if not path.exists():
        return []
    content = path.read_text(encoding="utf-8", errors="replace")
    return content.split("\n")[:-1]


def _read_log() -> List[dict]:
    """Committed, well-formed records. Like the graph, skip a damaged line."""
    out = []
    for line in committed_lines(links_path()):
        try:
            rec = json.loads(line)
        except ValueError:
            continue
        if isinstance(rec, dict) and all(isinstance(rec.get(k), str) and rec[k] for k in ("src", "dst")):
            out.append(rec)
    return out


def active_links() -> Dict[Tuple[str, str], dict]:
    """{(src, dst): last link record} for pairs whose last op is "link"."""
    state: Dict[Tuple[str, str], dict] = {}
    for rec in _read_log():
        key = (rec["src"], rec["dst"])
        if rec.get("op") == "unlink":
            state.pop(key, None)
        elif rec.get("op") == "link":
            rec.setdefault("relation", "related")
            state[key] = rec
    return state


class _Locked:
    """Exclusive lock on links.jsonl.lock: one writer at a time, across processes."""

    def __init__(self, *, blocking=True):
        self.blocking = blocking

    def __enter__(self):
        import fcntl
        p = links_path()
        p.parent.mkdir(parents=True, exist_ok=True)
        self.fd = os.open(str(p) + ".lock", os.O_RDWR | os.O_CREAT, 0o644)
        try:
            fcntl.flock(self.fd, fcntl.LOCK_EX | (0 if self.blocking else fcntl.LOCK_NB))
        except BaseException:
            os.close(self.fd)
            raise
        return self

    def __exit__(self, *exc):
        import fcntl
        fcntl.flock(self.fd, fcntl.LOCK_UN)
        os.close(self.fd)


def torn_path(path):
    return path.with_name(path.name + ".torn")


def _set_aside_torn_tail(path) -> None:
    """Under _Locked, move an unterminated tail to <journal>.torn before appending.

    No writer is active, so the tail is a crashed or partial write that was never
    acknowledged. Keeping its bytes aside preserves them for inspection; leaving it
    in place would glue the next record onto it.
    """
    if not path.exists():
        return
    with path.open("rb+") as stream:
        data = stream.read()
        if not data or data.endswith(b"\n"):
            return
        cut = data.rfind(b"\n") + 1
        fd = os.open(str(torn_path(path)), os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
        try:
            os.write(fd, data[cut:] + b"\n")
            os.fsync(fd)
        finally:
            os.close(fd)
        stream.truncate(cut)
        stream.flush()
        os.fsync(stream.fileno())


def _append(rec: dict, *, path=None) -> None:
    """Append one record as a single write (callers hold _Locked)."""
    p = path or links_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    _set_aside_torn_tail(p)
    line = json.dumps(rec, ensure_ascii=False) + "\n"
    fd = os.open(str(p), os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600 if path else 0o644)
    try:
        data = line.encode("utf-8")
        if os.write(fd, data) != len(data):
            raise OSError("Incomplete journal write")
        os.fsync(fd)
    finally:
        os.close(fd)


def _clean(reason: str, agent: str) -> Tuple[str, str]:
    reason = " ".join((reason or "").split())
    if not reason:
        raise ValueError("A link needs a reason: say why these two memories belong together.")
    if len(reason) > MAX_REASON:
        raise ValueError(f"Reason is too long ({len(reason)} > {MAX_REASON} characters).")
    agent = (agent or "").strip().lower()
    if not agent:
        raise ValueError("Agent name cannot be empty.")
    return reason, agent


def link(src: str, dst: str, reason: str, agent: str = "cli", relation: str = "related") -> dict:
    if relation not in RELATIONS:
        raise ValueError("relation must be one of: " + ", ".join(RELATIONS))
    reason, agent = _clean(reason, agent)
    ids = canonical_ids()
    s, d = canonical(src, ids), canonical(dst, ids)
    if s == d:
        raise ValueError("Cannot link a memory to itself.")
    with _Locked():
        return _link_locked(s, d, reason, agent, relation)


def _link_locked(s, d, reason, agent, relation, *, review_id=None, evidence=None):
    """Call under _Locked with validated canonical endpoints and metadata."""
    rec = {"op": "link", "relation": relation, "src": s, "dst": d, "reason": reason, "agent": agent,
           "ts": datetime.now().astimezone().isoformat(timespec="seconds")}
    if review_id is not None:
        rec["review_id"] = review_id
    if evidence is not None:
        rec["evidence"] = evidence
    existing = active_links()
    if (s, d) in existing or (relation == "contradicts" and
                              existing.get((d, s), {}).get("relation") == relation):
        raise ValueError(f"Already linked: {s} -> {d}.")
    _append(rec)
    return rec


def unlink(src: str, dst: str, reason: str, agent: str = "cli") -> dict:
    reason, agent = _clean(reason, agent)
    # ids may no longer exist (a removed note): unlink by the ids as stored
    ids = canonical_ids()
    s = ids.get(src.strip(), src.strip())
    d = ids.get(dst.strip(), dst.strip())
    rec = {"op": "unlink", "src": s, "dst": d, "reason": reason, "agent": agent,
           "ts": datetime.now().astimezone().isoformat(timespec="seconds")}
    with _Locked():
        existing = active_links()
        if (s, d) not in existing:
            if existing.get((d, s), {}).get("relation") != "contradicts":
                raise ValueError(f"No such link: {s} -> {d}.")
            rec["src"], rec["dst"] = d, s
        _append(rec)
    return rec


def memory_status(note_id: str) -> dict:
    from .critical import CriticalIndex
    ids = canonical_ids()
    key = canonical(note_id, ids)
    index = CriticalIndex(set(ids.values()), active_links())
    return {**index.resolve(key), "relations": index.relations.get(key, [])}


def list_links(note_id: Optional[str] = None) -> List[dict]:
    out = list(active_links().values())
    if note_id:
        out = [r for r in out if note_id in (r["src"], r["dst"])]
    return sorted(out, key=lambda r: (r["src"], r["dst"]))


def related_line(ids: List[str]) -> str:
    """The `**Related:**` line record_memory appends, after validating every id."""
    known = canonical_ids()
    canon = []
    for i in ids:
        c = canonical(i, known)
        if c not in canon:
            canon.append(c)
    return "**Related:** " + " ".join(f"[[{c}]]" for c in canon)
