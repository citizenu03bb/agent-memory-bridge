"""E4: prefix-only replay of synthetic memory histories."""
import csv
import hashlib
import json
from pathlib import Path
import re

from agent_memory_bridge.graph.core import _tokens
from .retrieve import retrieve

ROOT = Path(__file__).parent
DATA = ROOT / "e4.tsv"
ARCHIVE = ROOT / "e4.jsonl"
CHANGE = re.compile(r"\b(now|changed to|reverted to|rolled back to|instead|désormais|passe à|revient à|dorénavant)\b", re.I)
ENV = re.compile(r"\b(production|staging|préproduction)\b", re.I)


def action(text):
    match = re.search(r"`([^`]+)`", text)
    return match[1] if match else None


def propose(notes):
    """Only dated note texts in arrival order. Return suggestions, never write."""
    edges = []
    active = {}
    for key, text in notes.items():
        terms = set(_tokens(text))
        env = ENV.search(text)
        candidates = []
        for other, old in active.items():
            previous = ENV.search(old)
            if env and previous and env[1].casefold() != previous[1].casefold():
                continue
            overlap = len(terms.intersection(_tokens(old)))
            if overlap >= 2 and action(text) != action(old):
                candidates.append((overlap, old[:10], other))
        active[key] = text
        if candidates:
            other = max(candidates)[2]
            newer, older = sorted((key, other), key=lambda k: active[k][:10], reverse=True)
            if active[newer][:10] > active[older][:10] and CHANGE.search(active[newer]):
                edges.append((newer, older, "supersedes"))
                del active[older]
            else:
                edges.append((key, other, "contradicts"))
    return edges


def histories(reverse=False):
    groups = {}
    with DATA.open(encoding="utf-8") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            groups.setdefault(row["history"], []).append(row)
    for history, rows in groups.items():
        # Fix IDs without using the number of future arrivals.
        ascending = hashlib.sha256(history.encode()).digest()[0] % 2 == 0
        ids = ["n" + str(i if ascending != reverse else 4-i) for i in (1, 2, 3)]
        for lang in ("en", "fr"):
            notes, gold = {}, []
            for i, row in enumerate(rows):
                notes[ids[i]] = "2026-01-" + row["day"] + " " + row[lang]
                edge = row["edge"]
                if edge != "-":
                    src, rel, dst = edge
                    gold.append((ids[int(src)-1], ids[int(dst)-1],
                                 "supersedes" if rel == ">" else "contradicts"))
                queries = row["query_"+lang].split("|")
                expected = [ids[int(x)-1] if x != "?" else None for x in row["expect"].split("|")]
                yield dict(history=history, family=row["family"], split=row["split"], lang=lang,
                           step=i+1, notes=notes.copy(), gold=gold.copy(),
                           queries=list(zip(queries, expected, strict=True)))


def observe(notes, links, query):
    case = dict(query=query, links=links,
                notes={k: (v, {"scope": "project:demo"}) for k, v in notes.items()})
    payload = json.loads(retrieve(case, "C"))
    return payload["entries"], payload["omitted"]


def score(entries, notes, gold, expected):
    def short(key):
        return key.removeprefix("neutral:")

    stale = {b for _, b, rel in gold if rel == "supersedes"}
    quoted = [(short(e.get("current", e["id"])), action(e["excerpt"])) for e in entries if "excerpt" in e]
    first = quoted[0] if entries and "excerpt" in entries[0] else None
    exposed = sorted({key for key, _ in quoted} & stale)
    if expected is None:
        conflicts = [{short(a), short(b)} for e in entries for a, b in e.get("conflicts", [])]
        found = any({a, b} in conflicts for a, b, rel in gold if rel == "contradicts")
        ok = found and not quoted
    else:
        target = (expected, action(notes[expected]))
        found, ok = target in quoted, first == target
    return dict(first=first, exposed=exposed, stale_choice=bool(first and first[0] in stale),
                found=found, correct=ok)


def replay(reverse=False):
    for snapshot in histories(reverse):
        notes, gold = snapshot["notes"], snapshot["gold"]
        proposals = propose(notes)
        for query, expected in snapshot["queries"]:
            arms = {}
            for arm, edges in (("current", []), ("review", proposals), ("oracle", gold)):
                entries, omitted = observe(notes, edges, query)
                arms[arm] = dict(entries=entries, omitted=omitted, **score(entries, notes, gold, expected))
            yield dict(**snapshot, reverse=reverse, query=query, expected=expected, proposals=proposals, arms=arms)


if __name__ == "__main__":
    for reverse in (False, True):
        for record in replay(reverse):
            print(json.dumps(record, ensure_ascii=False, separators=(",", ":")))
