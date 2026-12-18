"""Small, read-only entry point into the federated store."""
import json
import os
import re
from pathlib import Path

from .core import parse_frontmatter
from .graph.core import CODEX_GLOBALS, Graph, _tokens, tfidf


def _counter():
    path = os.environ.get("AMB_TOKENIZER_JSON")
    if not path:
        return "estimated:UTF8-bytes", lambda text: len(text.encode("utf-8"))
    try:
        from tokenizers import Tokenizer
        tokenizer = Tokenizer.from_file(path)
        tokenizer.no_truncation()
        tokenizer.no_padding()
    except Exception as exc:
        raise ValueError(f"Check AMB_TOKENIZER_JSON and the tokenizers installation: {exc}") from exc
    return "exact:local-tokenizer", lambda text: len(tokenizer.encode(text, add_special_tokens=False).ids)


def _line(value):
    return " ".join(str(value).split())


def _scope(node, meta):
    if node["store"] == "claude":
        return node["scope"].removeprefix("Projects-").casefold()
    if node["store"] == "codex":
        if node["id"] in CODEX_GLOBALS:
            return "global"
        cwd = re.search(r"^cwd:[ \t]*(.+)$", node["text"], re.M)
        if not cwd or not cwd[1].strip():
            return None
        path = Path(cwd[1].strip())
        if path.is_absolute() and path.resolve() == Path.home().resolve():
            return "global"
        return path.name.casefold()
    scope = str(meta.get("scope", "shared")).casefold()
    return "global" if scope == "shared" else scope.removeprefix("project:")


def _comparable(task, meta):
    """Ranking hint only. Conflicting numeric settings veto a context boost."""
    context = str(meta.get("context", "")).casefold()
    numbers = set(re.findall(r"\d+", context))
    requested = set(re.findall(r"\d+", task))
    if numbers and requested and not requested <= numbers:
        return False
    return bool(set(_tokens(context)) & set(_tokens(task)) or numbers & requested)


def _attempt(entry, meta, source):
    maturity = meta.get("maturity", "unknown")
    entry["graph_status"] = entry.pop("status")
    entry["maturity"] = maturity
    entry["source"] = source
    entry["evidence_check"] = meta.get("evidence_check", "unverified")
    entry["context"] = _line(meta.get("context", "unknown"))
    entry["limits"] = _line(meta.get("limits", "recorded context only"))
    if maturity in ("reproduced", "invalidated"):
        entry["review_source"] = _line(meta.get(maturity + "_evidence", "unverified"))
        entry["review_reason"] = _line(meta.get(maturity + "_reason", "unknown"))
    if maturity in ("observed", "reproduced"):
        entry["excerpt"] = f"Tried: {_line(meta.get('title', ''))}. Outcome: {_line(meta.get('outcome', ''))}"


def _rank(graph, project, task):
    """Rank scoped lexical matches first, then expand one real graph hop."""
    terms = set(_tokens(task))
    project_terms = set(_tokens(project))
    docs, parsed, pinned = {}, {}, set()
    for key, node in graph.nodes.items():
        meta, body = parse_frontmatter(node["text"])
        if node["store"] == "shared" and not meta and node["text"].lstrip("\ufeff").lstrip().startswith(("---\n", "---\r\n")):
            raise ValueError(f"Cannot check pins: invalid frontmatter in {key}")
        scope = _scope(node, meta)
        tags = meta.get("tags", [])
        tags = {str(t).casefold() for t in tags} if isinstance(tags, list) else set()
        local = scope == project
        if not local and scope != "global":
            continue
        if (local and ("pinned" in tags or meta.get("pinned") is True)) or "pinned:" + project in tags:
            pinned.add(key)
        tags = {t for t in tags if t != "pinned" and not t.startswith("pinned:")}
        docs[key] = node["name"] + " " + body
        parsed[key] = (local, set(_tokens(" ".join(sorted(tags)))), body, meta)

    scores = {}
    for key, vector in tfidf(docs).items():
        local, tags, _, meta = parsed[key]
        # Keep a lexical floor even for a one-document corpus (zero IDF).
        hits = terms.intersection(vector)
        relevant_project = bool(project_terms) and project_terms <= vector.keys() | tags
        # Distant matches in a long global note are poor evidence of relevance.
        if not (local or relevant_project or tags & terms or key in pinned):
            if len(hits) < 2 or not any(len(hits.intersection(_tokens(line))) >= 2
                                       for line in docs[key].splitlines()):
                continue
        score = sum(vector[t] + 0.1 for t in sorted(hits))
        score += len(tags & terms)
        if meta.get("kind") == "attempt" and score and _comparable(task, meta):
            score *= 2
        if score or key in pinned:
            scores[key] = score * (1.5 if local or relevant_project else 1)
    for key, score in list(scores.items()):
        if score:
            for neighbor in graph.adj[key]:
                if neighbor in docs and (parsed[neighbor][0] or neighbor in scores):
                    scores[neighbor] = max(scores.get(neighbor, 0), 0.25 * score)

    seen = set()
    for key in sorted(scores, key=lambda k: (k not in pinned, -scores[k], k)):
        state = graph.critical.resolve(key)
        current = state["current"]
        entry = {"id": key, "status": state["status"]}
        if key in pinned:
            entry["pinned"] = True
        if state["conflicts"]:
            entry["conflicts"] = state["conflicts"]
        if state["issues"]:
            entry["issues"] = state["issues"]
        if current and current != key:
            entry["current"] = current
        # Never quote a stale or contested instruction. Keep cross-project
        # corrections visible by ID without importing their text.
        if current in parsed and not state["conflicts"] and not state["issues"]:
            _, _, body, meta = parsed[current]
            source = _line(meta.get("evidence") or current)
            fingerprint = (_line(body) or current, source if meta.get("evidence") else "")
            if key not in pinned and fingerprint in seen:
                continue
            seen.add(fingerprint)
            if meta.get("kind") == "attempt":
                _attempt(entry, meta, source)
                yield entry
                continue
            lines = [line.strip() for line in body.splitlines() if line.strip()]
            best = max(lines, key=lambda line: len(terms.intersection(_tokens(line))), default="")
            entry["source"] = source
            excerpt = _line(best or graph.nodes[current]["name"])
            entry["excerpt"] = excerpt if len(excerpt) <= 240 else excerpt[:239] + "…"
        yield entry


def _json(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def _text(entry):
    label = "attempt:" + entry["maturity"] if "maturity" in entry else entry["status"]
    if entry.get("pinned"):
        label = "PIN " + label
    line = f"[{label}] memory_id={_json(entry['id'])}"
    if "current" in entry:
        line += " -> current_id=" + _json(entry["current"])
    for field in ("conflicts", "issues"):
        if field in entry:
            line += f" {field}=" + _json(entry[field])
    if "maturity" in entry:
        if "excerpt" in entry:
            line += " | " + _json(entry["excerpt"])
        line += " | Observed only in: " + _json(entry["context"]) + " (" + _json(entry["limits"]) + ")"
        for field in ("source", "evidence_check", "review_source", "review_reason"):
            if field in entry:
                line += f" | {field}=" + _json(entry[field])
    elif "excerpt" in entry:
        if entry["source"] != entry.get("current", entry["id"]):
            line += " | source=" + _json(entry["source"])
        line += " | " + _json(entry["excerpt"])
    return line


def brief(project: str, task: str, budget: int = 1500, format: str = "text") -> str:
    """Budget includes the entire serialized response, including its final newline."""
    project = project.strip().casefold()
    if not project or not task.strip() or budget <= 0 or format not in ("text", "json"):
        raise ValueError("Provide project, task, positive budget and format text or json.")
    mode, count = _counter()
    graph = Graph(source="all", strict=True, codex_globals=True)
    candidates = list(_rank(graph, project, task))
    pins = [e["id"] for e in candidates if e.get("pinned")]
    follow = "search / read / memory_neighbors"

    def render(entries, follow=follow, **signals):
        included = {e["id"] for e in entries}
        missing = [key for key in pins if key not in included]
        omitted = len(candidates) - len(entries)
        if format == "json":
            return _json(dict(missing_pins=missing, omitted=omitted, coverage="unknown",
                              counting=mode, follow_up=follow, **signals, entries=entries)) + "\n"
        alert = "MISSING PINS: " + ", ".join(missing) + "\n" if missing else ""
        header = f"{mode} | omitted={omitted} | semantic coverage unknown | {follow}"
        for key, value in signals.items():
            header += f" | {key}={_json(value)}"
        return alert + "\n".join([header] + [_text(e) for e in entries]) + "\n"

    selected = []
    output = render(selected)
    if count(output) > budget:
        raise ValueError(f"Budget too small for warnings and {len(pins)} pin IDs. "
                         f"Retry with --budget {count(output)} or more ({mode}).")
    for entry in candidates:
        trial = render(selected + [entry])
        if count(trial) <= budget:
            selected.append(entry)
            output = trial

    # Enrich only the selected context. Suggestions never displace a pin,
    # alter ranking, or hide an excerpt. Prefer a count over a partial ID.
    if not selected:
        return output
    # A deferred pair is still undecided: show its count after pending signals,
    # so a deferral cannot silently disappear from every brief.
    from .reviews import open_for
    keys = {entry.get("current", entry["id"]) for entry in selected}
    try:
        found = open_for(graph, keys)
    except Exception:
        trial = render(selected, reviews_unavailable=True)
        if count(trial) > budget:
            trial = render(selected, follow="read", reviews_unavailable=True)
        return trial if count(trial) <= budget else output
    pending, deferred = found["pending"], found["deferred"]
    later = [{"deferred_reviews": len(deferred)}, {}] if deferred else [{}]
    trials = []
    if pending:
        trials += [dict(pending_reviews=len(pending), **({"review_ids": pending[:n]} if n else {}), **d)
                   for n in range(min(3, len(pending)), -1, -1) for d in later]
    elif deferred:
        trials.append(later[0])
    for signals in trials:
        trial = render(selected, **signals)
        if count(trial) <= budget:
            return trial
    if pending:   # Worth shortening follow-up; a deferral alone is not.
        trial = render(selected, follow="read", pending_reviews=len(pending))
        if count(trial) <= budget:
            return trial
    return output
