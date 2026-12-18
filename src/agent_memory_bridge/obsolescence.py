"""Read-only, deterministic review suggestions over an already visible graph.

No proposal changes availability, status or the pool for subsequent comparisons.
Only likely_supersedes has a direction (src replaces dst).
"""
from dataclasses import dataclass, replace
from datetime import date, datetime, timezone
import re
from typing import Literal

from .brief import _scope
from .core import parse_frontmatter
from .graph.core import Graph, _fold, _tokens

Kind = Literal["likely_supersedes", "possible_conflict", "needs_context"]


@dataclass(frozen=True)
class Proposal:
    src: str
    dst: str
    kind: Kind
    reasons: tuple[str, ...]


@dataclass(frozen=True)
class _Note:
    key: str
    scope: str
    text: str
    terms: frozenset[str]
    tags: frozenset[str]
    values: tuple[str, ...]
    day: date | None
    minute: datetime | None
    effective: bool
    title: frozenset[str] = frozenset()
    lead: tuple["_Note", ...] = ()
    parts: tuple["_Note", ...] = ()


# The rules in _compare read one statement. Every calibration fixture (E4, E4 bis,
# E4 ter) has at most 10 terms; real notes often hold dozens of facts, where a
# cue, value or "also" anywhere in the text says nothing about the shared one.
_LONG = 25
_SPLIT = re.compile(r"\n+|(?<=[.!?;])\s+(?=[A-Z\u00C0-\u00DD`*(\"'])")
_RANK = {"likely_supersedes": 0, "possible_conflict": 1, "needs_context": 2}


def _values(text):
    return (tuple(re.findall(r"`([^`\n]+)`", text))
            or tuple(re.findall(r"(?<!\w)\d+(?:[.,]\d+)?(?:\s*(?:ms|gb|mb|kw|px|%|[smhd]))?(?!\w)",
                                text, re.I))
            or tuple(re.findall(r"\b[\w.-]+\s*=\s*([^\s;,]+)", text)))


def _statements(note, text):
    out = []
    for raw in _SPLIT.split(text):
        raw = re.sub(r"^\s*(?:[-*+>]|\d+[.)]|#+)\s*", "", raw).strip()
        terms = frozenset(_tokens(raw))
        if len(terms) >= 4:
            out.append(replace(note, text=_fold(raw), terms=terms, values=_values(raw),
                               title=frozenset(), lead=(), parts=()))
    return tuple(out)


def _time(value):
    """Do not invent midnight or a timezone for a partial date."""
    try:
        raw = str(value).strip()
        if len(raw) == 10:
            return date.fromisoformat(raw), None
        dt = datetime.fromisoformat(raw[:-1] + "+00:00" if raw.endswith("Z") else raw)
        if dt.tzinfo is None:
            return dt.date(), None
        dt = dt.astimezone(timezone.utc).replace(second=0, microsecond=0)
        return dt.date(), dt
    except (ValueError, OverflowError):
        return None, None


def _note(node):
    meta, text = parse_frontmatter(node["text"])
    if not meta and text.lstrip().startswith(("---\n", "---\r\n")):
        return None
    if node["store"] == "shared":
        scope = str(meta.get("scope", "shared")).casefold()
        if not re.fullmatch(r"shared|project:[\w-]+", scope) or meta.get("kind") == "attempt":
            return None
    else:
        scope = _scope(node, meta)
        if not scope:
            return None
        scope = "shared" if scope == "global" else "project:" + scope
    tags = meta.get("tags", [])
    if not isinstance(tags, list):
        tags = []
    tags = frozenset(t.casefold() for t in tags if isinstance(t, str) and not t.startswith("pinned"))
    text = re.sub(r"\[\[[^\]\n]+\]\]", "", text).strip()
    if not text:
        return None
    day, minute = _time(meta.get("effective_at", meta.get("date")))
    terms = frozenset(_tokens(text))
    note = _Note(node["id"], scope, _fold(text), terms, tags, _values(text), day, minute,
                 "effective_at" in meta)
    if len(terms) <= _LONG:
        return note
    # A title or description summarizes the note and is compared as a statement.
    heads = [meta[f] for f in ("title", "name", "description") if isinstance(meta.get(f), str)]
    title = frozenset(t for t in _tokens(re.sub(r"[_-]", " ", heads[0] if heads else ""))
                      if not t.isdigit())
    lead = _statements(note, "\n".join(h for h in heads if not re.fullmatch(r"[\w-]+", h)))
    return replace(note, title=title, lead=lead, parts=_statements(note, text))


def _has(pattern, text):
    return bool(re.search(r"\b(?:" + pattern + r")\b", text))


_SCOPES = ("guest|invite", "admin|administrateur", "staging|preproduction", "prod|production",
           "development|developpement", "test|testing", "local", "remote|distant")
_PROPERTIES = ("address|adresse", "port", "format", "destination", "name|nom|renomme|renamed",
               "timeout|delai", "progress|avancement", "plugin|module", "startup|demarrage",
               "duration|duree", "interval|intervalle", "width|largeur", "height|hauteur")
_DONE = r"completed|finished|done|terminees?|termines?|achevees?|acheves?"
_PROGRESS = r"progress|milestone|phases?|avancement|etapes?"
_TASK = r"pending|to do|install|implement|export|a faire|installer|implementer|exporter|etendre"
_DURABLE = r"must|always|every|daily|doit|toujours|chaque"
_CHANGE = (r"now|changed to|reverted to|rolled back to|instead|replaces?|supersedes|"
           r"desormais|passe a|revient a|dorenavant|remplace|mis a jour")
_FILLERS = frozenset(_tokens("now changed reverted rolled back instead replaces supersedes "
                             "desormais passe revient dorenavant remplace mis jour vaut uses using"))
_MIGRATION = r"renamed|migrated|renomme[es]*|migre[es]*|migration"
_CURRENT = r"current|live|final|in effect|en vigueur|actuel(?:le)?|finale"
_REQUIREMENT = r"requires?|required|exige|selon|per|must|doit"
_UNCERTAIN = r"proposed|planned|might|would|not|never|proposal|draft|if|proposee?|prevu|pourrait|pas|jamais|si"


def _facets(patterns, text):
    return {i for i, pattern in enumerate(patterns) if _has(pattern, text)}


def _order(a, b):
    if a.minute and b.minute:
        return a.minute, b.minute
    return a.day, b.day


def _pair(a, b):
    """Short notes are single statements. Long notes need a shared subject, then
    the statement rules apply to aligned statements, never to the whole text."""
    if not (a.parts or b.parts):
        return _compare(a, b)
    if a.scope != b.scope or not (a.tags & b.tags or len(a.title & b.title) >= 2):
        return None
    found = []
    # Summaries of one subject share most title words; then a changed value in
    # them stands for the note, even when each summary also says more.
    small = min(len(a.title), len(b.title))
    summary = bool(small) and len(a.title & b.title) >= 0.5 * small
    for x in a.lead or (a,):
        for y in b.lead or (b,):
            found.append(_compare(x, y, same_subject=summary))
    for x in a.parts or (a,):
        for y in b.parts or (b,):
            common = x.terms & y.terms
            if len(common) >= 3 and len(common) >= 0.6 * min(len(x.terms), len(y.terms)):
                found.append(_compare(x, y))
    found = [p for p in found if p]
    if not found:
        return None
    best = min(found, key=lambda p: _RANK[p.kind])
    return replace(best, reasons=(*best.reasons, "statement_match"))


def _compare(a, b, same_subject=False):
    if a.scope != b.scope or a.text == b.text:
        return None
    common = a.terms & b.terms
    tags = a.tags & b.tags
    if not common or (len(common) < 2 and not tags):
        return None
    left, right = _order(a, b)
    dated = bool(left and right and left != right)
    if dated and left > right:
        a, b = b, a
    x, y = a.text, b.text
    if _facets(_SCOPES, x) != _facets(_SCOPES, y):
        return None
    px, py = _facets(_PROPERTIES, x), _facets(_PROPERTIES, y)
    if px and py and px.isdisjoint(py):
        return None
    if _has(r"adds|also|in addition|ajoute|egalement|en complement", y):
        return None

    done = _has(_DONE, y)
    progress = _has(_PROGRESS, x) and _has(_PROGRESS, y)
    if done and (_has(_DURABLE, x) or (not progress and _has("and|et", x) and not _has("and|et", y))):
        return None
    completion = done and (progress or (_has(_TASK, x) and not _has(_PROGRESS, y)))
    changed = bool(a.values and b.values and a.values != b.values)
    migration = _has(_MIGRATION, y)
    update = _has(_CHANGE, y)
    # Identical framing with one changed literal supports a value update.
    # An unordered bag of words would also match reversed subject/object pairs.
    same_field = (changed and len(a.values) == len(b.values) == 1
                  and x.replace(_fold(a.values[0]), "#", 1) == y.replace(_fold(b.values[0]), "#", 1))
    dense = same_subject or len(common) >= 0.6 * max(len(a.terms), len(b.terms))
    requirement = _has(_REQUIREMENT, x + " " + y)
    current = changed and dense and _has(_CURRENT, y)
    if migration and not (px & py or dense):
        return None
    if not (completion or migration or update or (changed and (dense or requirement or px & py))):
        return None
    if a.values and a.values == b.values and not completion:
        return None

    reasons = ["shared_terms"]
    if tags:
        reasons.append("shared_tags")
    if changed:
        reasons.append("different_values")
    if completion:
        reasons.append("completion")
    elif migration:
        reasons.append("migration")
    elif update:
        reasons.append("change_cue")
    elif current:
        reasons.append("current_state")
    elif same_field:
        reasons.append("same_statement")

    # A change marker is insufficient when the subject also changes.
    drift = update and bool(a.terms - common - _FILLERS) and bool(b.terms - common - _FILLERS)
    # A leading literal can be the entity (e.g. a hostname), not a setting.
    subject = changed and x.startswith("`") and y.startswith("`") and a.values[0] != b.values[0]
    uncertain = _has(_UNCERTAIN, y) or "?" in y or drift or subject
    if subject or drift:
        reasons.append("subject_mismatch")
    if uncertain or a.effective != b.effective:
        kind = "needs_context"
        reasons.append("uncertain_change" if uncertain else "mixed_date_basis")
    elif dated and (completion or migration or (changed and update)
                    or (not requirement and (same_field or current))):
        kind = "likely_supersedes"
        reasons.append("effective_order" if a.effective else "recorded_order")
    elif changed and (update or same_field or px & py or requirement):
        kind = "possible_conflict"
    else:
        kind = "needs_context"
    if not dated:
        reasons.append("ambiguous_time")
    return Proposal(b.key, a.key, kind, tuple(reasons))


def detect_obsolescence(graph: Graph, note_id: str) -> list[Proposal]:
    """Compare one canonical ID with active peers. Existing graph decisions win.

    Dates use optional ISO effective_at, otherwise date. Attempts have a separate
    evidence review lifecycle. A related edge alone does not resolve a change.
    """
    node = graph.nodes[note_id]
    if graph.critical.resolve(note_id)["status"] != "active":
        return []
    focus = _note(node)
    if focus is None:
        return []
    proposals = []
    for key in sorted(graph.nodes):
        if key == note_id or graph.critical.resolve(key)["status"] != "active":
            continue
        peer = _note(graph.nodes[key])
        if peer is not None:
            proposal = _pair(peer, focus)
            if proposal:
                proposals.append(proposal)
    return proposals
