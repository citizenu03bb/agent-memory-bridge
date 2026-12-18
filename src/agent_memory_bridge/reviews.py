"""Explicit, persistent review of R1 suggestions. No source notes are written.

reviews.jsonl stores proposals, deferrals and rejections. An accepted decision
is the link event itself, even after an explicit unlink. Both logs share the
same writer lock. The queue contains no copies of note bodies.
"""
import hashlib
import json
from datetime import datetime

from .graph import links
from .graph.core import Graph
from .obsolescence import detect_obsolescence

_OPEN = ("pending", "deferred")
REVIEW_STATES = (*_OPEN, "rejected", "accepted", "stale")
_RELATIONS = {"likely_supersedes": "supersedes", "possible_conflict": "contradicts"}


def reviews_path():
    return links.links_path().with_name("reviews.jsonl")


def _identity(graph, src, dst):
    # Both scan directions address the same pair of content revisions.
    parts = [(key, hashlib.sha256(graph.nodes[key]["text"].encode()).hexdigest())
             for key in sorted((src, dst))]
    return hashlib.sha256(json.dumps(parts).encode()).hexdigest()


def _event(status, agent, **fields):
    return dict(status=status, agent=agent, ts=datetime.now().astimezone().isoformat(), **fields)


class JournalError(ValueError):
    """A damaged committed line. Retrying cannot help until it is moved aside."""


def _replay():
    rows = {}
    path = reviews_path()
    # An unterminated tail was never acknowledged: skip it here, set it aside on
    # the next write. Any other damaged line stops the queue rather than guess.
    for i, line in enumerate(links.committed_lines(path), 1):
        try:
            event = json.loads(line)
            key = event["id"]
            if not all(isinstance(event[k], str) and event[k]
                       for k in ("id", "status", "ts", "agent")):
                raise ValueError
            if event["status"] == "pending" and key not in rows:
                if (event["kind"] not in (*_RELATIONS, "needs_context")
                        or not all(isinstance(event[k], str) and event[k] for k in ("src", "dst"))
                        or event["src"] == event["dst"]
                        or event["focus"] not in (event["src"], event["dst"])
                        or not isinstance(event["reasons"], list)):
                    raise ValueError
                rows[key] = {**event, "history": [event]}
            elif (event["status"] in ("deferred", "rejected") and key in rows
                  and rows[key]["status"] in _OPEN and event["reason"]):
                rows[key]["status"] = event["status"]
                rows[key]["history"].append(event)
            else:
                raise ValueError
        except (KeyError, TypeError, ValueError) as exc:
            raise JournalError(f"Invalid review journal {path} at line {i}: move that line "
                               f"aside to {links.torn_path(path).name}, then retry") from exc
    # Same tolerant view as the graph: a damaged links line is no link for anyone.
    for link in links._read_log():
        key = link.get("review_id")
        if link.get("op") == "link" and key in rows:
            if (rows[key]["status"] not in _OPEN
                    or {link["src"], link["dst"]} != {rows[key]["src"], rows[key]["dst"]}
                    or link.get("relation") not in _RELATIONS.values()):
                raise JournalError("Inconsistent review decision in links journal")
            rows[key]["status"] = "accepted"
            rows[key]["history"].append({**link, "status": "accepted"})
    return rows


def _current(graph, row):
    src, dst = row["src"], row["dst"]
    return (all(k in graph.nodes and graph.critical.resolve(k)["status"] == "active" for k in (src, dst))
            and row["id"] == _identity(graph, src, dst))


def enqueue_reviews(note_id: str, agent: str, *, blocking: bool = True) -> list[dict]:
    """Append only unseen versions. Repeating a scan never reopens a decision."""
    agent = agent.strip().lower()
    if not agent:
        raise ValueError("Agent name cannot be empty.")
    with links._Locked(blocking=blocking):
        graph = Graph(source="all", strict=True)
        focus = links.canonical(note_id)
        if focus not in graph.nodes:
            raise ValueError("Note outside review catalog")
        rows = _replay()
        created = []
        for p in detect_obsolescence(graph, focus):
            key = _identity(graph, p.src, p.dst)
            if key in rows:
                continue
            event = _event("pending", agent, id=key, src=p.src, dst=p.dst,
                           kind=p.kind, reasons=list(p.reasons), focus=focus)
            links._append(event, path=reviews_path())
            created.append(event)
        return created


def list_reviews(status: str | None = "pending") -> list[dict]:
    """In proposal order. None includes terminal decisions and stale proposals."""
    if status is not None and status not in REVIEW_STATES:
        raise ValueError("Unknown review status")
    with links._Locked():
        rows = _replay()
        if any(row["status"] in _OPEN for row in rows.values()):
            graph = Graph(source="all", strict=True)
            for row in rows.values():
                if row["status"] in _OPEN and not _current(graph, row):
                    row["status"] = "stale"
        return [r for r in rows.values() if status is None or r["status"] == status]


def decision_evidence(evidence: str | None, required: bool) -> str | None:
    """What the decider checked. Same formats as record, plus an observed command."""
    if evidence is None or not str(evidence).strip():
        if required:
            raise ValueError("Accepting or rejecting a review needs evidence of what you checked: "
                             "'file:<path>#<line>', 'commit:<hash>', 'cmd:<command> -> <observed result>' "
                             "or 'user:<instruction>'. Without one, defer.")
        return None
    evidence = " ".join(str(evidence).split())
    if len(evidence) > links.MAX_REASON:
        raise ValueError(f"Evidence is too long ({len(evidence)} > {links.MAX_REASON} characters).")
    if evidence.startswith("cmd:"):
        command, _, observed = evidence[4:].partition("->")
        if not command.strip() or not observed.strip():
            raise ValueError("'cmd:' evidence needs the command and what it showed: 'cmd:<command> -> <result>'.")
        return f"cmd:{command.strip()} -> {observed.strip()}"
    from .core import validate_evidence
    try:
        return validate_evidence(evidence)
    except ValueError:
        raise ValueError("Unrecognized evidence. Use 'file:<path>#<line>', 'commit:<hash>', "
                         "'cmd:<command> -> <result>' or 'user:<instruction>'.") from None


def decide_review(review_id: str, decision: str, reason: str, agent: str, *,
                  evidence: str | None = None,
                  relation: str | None = None, replacement: str | None = None) -> dict:
    """Accept, reject or defer. Explicitly identify a replacement for ambiguous pairs."""
    if decision not in ("accept", "reject", "defer"):
        raise ValueError("Expected accept, reject or defer")
    reason, agent = links._clean(reason, agent)
    evidence = decision_evidence(evidence, required=decision != "defer")
    with links._Locked():
        row = _replay().get(review_id)
        if not row or row["status"] not in _OPEN:
            raise ValueError("Unknown or closed review")
        graph = Graph(source="all", strict=True)
        if not _current(graph, row):
            raise ValueError("Stale review: recheck the notes and graph")
        if decision != "accept":
            if relation is not None or replacement is not None:
                raise ValueError("Only acceptance can specify a link")
            event = _event("rejected" if decision == "reject" else "deferred",
                           agent, id=review_id, reason=reason, **({"evidence": evidence} if evidence else {}))
            links._append(event, path=reviews_path())
            return event

        src, dst = row["src"], row["dst"]
        # Never trust a saved suggestion alone to authorize a graph mutation.
        if not any((p.src, p.dst, p.kind) == (src, dst, row["kind"])
                   for p in detect_obsolescence(graph, row["focus"])):
            raise ValueError("Stale review: suggestion changed")
        if relation is None:
            relation = _RELATIONS.get(row["kind"])
        if relation == "supersedes":
            if replacement is None and row["kind"] == "likely_supersedes":
                replacement = src
            if replacement not in (src, dst):
                raise ValueError("Identify the replacement by canonical ID")
            if replacement == dst:
                src, dst = dst, src
        elif relation != "contradicts" or replacement is not None:
            raise ValueError("Specify supersedes with a replacement or contradicts")
        link = links._link_locked(src, dst, reason, agent, relation, review_id=review_id, evidence=evidence)
        return {**link, "status": "accepted"}


def scan(note_id: str, agent: str) -> dict:
    """Bound the write receipt. Use the filtered list to inspect a large batch."""
    rows = enqueue_reviews(note_id, agent)
    return {"created": len(rows), "items": rows[:10], "truncated": len(rows) > 10}


def page(status: str = "pending", node: str | None = None, limit: int = 10, offset: int = 0) -> dict:
    """Compact summaries only. Exact stored IDs also work for deleted notes."""
    if not 1 <= limit <= 100 or offset < 0:
        raise ValueError("Use limit 1..100 and a non-negative offset")
    rows = list_reviews(None if status == "all" else status)
    if node is not None:
        key = links.canonical_ids().get(node, node)
        rows = [r for r in rows if key in (r["src"], r["dst"])]
    end = offset + limit
    fields = ("id", "status", "src", "dst", "kind", "reasons")
    return {"total": len(rows), "next_offset": end if end < len(rows) else None,
            "items": [{k: row[k] for k in fields} for row in rows[offset:end]]}


def get_review(review_id: str) -> dict:
    """Include audit events without copying the notes into the response."""
    for row in list_reviews(None):
        if row["id"] == review_id:
            return row
    raise ValueError("Unknown review")


def after_record(note_id: str, agent: str) -> dict:
    """Best effort after commit. A failed scan can be repeated without duplicates."""
    try:
        rows = enqueue_reviews(note_id, agent, blocking=False)
    except JournalError as exc:
        return {"node": note_id, "skipped": "JournalError", "detail": str(exc)}
    except Exception as exc:
        return {"node": note_id, "skipped": type(exc).__name__}
    return {"node": note_id, "created": len(rows)}


def record_notice(result: dict, *, mcp=False) -> str:
    report = result.get("reviews", {})
    if not report.get("created") and not report.get("skipped"):
        return ""
    node = report["node"]
    if report.get("skipped") == "JournalError":
        return f"[reviews] Queue unavailable: {report['detail']}."
    if "skipped" in report:
        retry = f"enqueue_reviews(node={node!r}, agent={result['agent']!r})" if mcp else f"review scan {node}"
        return f"[reviews] Scan incomplete ({report['skipped']}). Retry with {retry}."
    follow = f"list_reviews(node={node!r})" if mcp else f"review list --node {node}"
    return f"[reviews] Queued {report['created']}. No links created. Check {follow}."


def open_for(graph: Graph, keys: set[str]) -> dict[str, list[str]]:
    """{"pending": ids, "deferred": ids} of current pairs touching keys, in proposal order.

    Read only the journals, using the same snapshot as brief for visibility and
    freshness. Do not create a lock file on a read. A concurrent append in
    progress is an unterminated tail, which the replay skips.
    """
    found = {status: [] for status in _OPEN}
    if not keys or not reviews_path().exists():
        return found
    for row in _replay().values():
        if (row["status"] in _OPEN and (row["src"] in keys or row["dst"] in keys)
                and _current(graph, row)):
            found[row["status"]].append(row["id"])
    return found
