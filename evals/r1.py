"""Replay R1 without mutating a store. Only anonymized decisions leave the private replay."""
import argparse
import csv
from datetime import datetime, timezone
import json
from types import SimpleNamespace

from agent_memory_bridge.core import serialize_frontmatter
from agent_memory_bridge.graph.core import note_from
from agent_memory_bridge.graph.critical import CriticalIndex
from agent_memory_bridge.obsolescence import detect_obsolescence
from . import e4, e4ter, e4ter_report

ARCHIVE = e4.ROOT / "r1.json"
REPLACE = "likely_supersedes"
CONFLICT = "possible_conflict"


def predict(notes):
    keys = [f"neutral:n{i}" for i in range(len(notes))]
    nodes = {key: note_from(key, serialize_frontmatter({"date": date}, body))
             for key, (date, body) in zip(keys, notes, strict=True)}
    graph = SimpleNamespace(nodes=nodes, critical=CriticalIndex(nodes, {}))
    return [[keys.index(p.src), keys.index(p.dst), p.kind]
            for p in detect_obsolescence(graph, keys[-1])]


def synthetic(reverse=False):
    for snap in e4.histories(reverse):
        if snap["step"] == 1:
            continue
        keys = list(snap["notes"])
        gold = [[keys.index(a), keys.index(b), REPLACE if rel == "supersedes" else CONFLICT]
                for a, b, rel in snap["gold"] if keys[-1] in (a, b)]
        notes = [s.split(" ", 1) for s in snap["notes"].values()]
        yield "E4", snap["history"], snap["lang"], predict(notes), gold
    with (e4.ROOT / "e4ter.tsv").open(encoding="utf-8") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            gold = {"forward": [[1, 0, REPLACE]], "reverse": [[0, 1, REPLACE]],
                    "dispute": [[1, 0, CONFLICT]], "skip": []}[row["gold"]]
            for lang in ("en", "fr"):
                notes = [("2026-01-" + row[t] + ":00+00:00", row[lang + suffix])
                         for t, suffix in (("earlier", "_before"), ("later", "_after"))]
                yield "E4 ter", row["case"], lang, predict(notes), gold


def private():
    if e4ter.collect() != json.loads(e4ter.ARCHIVE.read_text()):
        raise ValueError("E4 ter features changed")
    folder = e4ter.e4blind.e4bis.PRIVATE
    histories = json.loads((folder / "input.json").read_text())
    minutes = json.loads((folder / "minutes.json").read_text())
    result = []
    for h, times in zip(histories, minutes, strict=True):
        notes = [(datetime.fromtimestamp(t*60, timezone.utc).isoformat(), body)
                 for t, (_, body, _) in zip(times, h["notes"], strict=True)]
        result.append([predict(notes[:j+1]) for j in range(1, len(notes))])
    return result


def score(decisions):
    pairs = obsolete = found = typed = alerts = compatible = wrong = 0
    for history, row in zip(decisions, e4ter_report.reference(), strict=True):
        stale = set()
        for j, (edges, event) in enumerate(zip(history, row["events"], strict=True), 1):
            pending = {}
            for a, b, kind in edges:
                i = min(a, b)
                if (max(a, b) != j or not 0 <= i < j or i in pending
                        or kind not in (REPLACE, CONFLICT, "needs_context")):
                    raise ValueError("Invalid pair")
                pending[i] = (a, kind)
            alerts += len(edges)
            for i, (x, y) in enumerate(event["labels"]):
                if x != y or x not in ("replace", "compatible"):
                    raise ValueError((x, y))
                pairs += 1
                correct = pending.get(i) == (j, REPLACE)
                wrong += i in pending and pending[i][1] == REPLACE and not (correct and x == "replace")
                if x == "compatible":
                    compatible += i in pending
                elif i not in stale:
                    stale.add(i)
                    obsolete += 1
                    found += i in pending
                    typed += correct
    return dict(pairs=pairs, obsolete=obsolete, found=found, typed=typed, alerts=alerts,
                compatible=compatible, wrong=wrong)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rebuild", action="store_true", help="Requires private inputs")
    if parser.parse_args().rebuild:
        data = private()
        print(score(data))
        ARCHIVE.write_text(json.dumps(data) + "\n")
    else:
        print(score(json.loads(ARCHIVE.read_text())))
    for suite in ("E4", "E4 ter"):
        rows = [(case, lang) for name, case, lang, actual, gold in synthetic()
                if name == suite and actual != gold]
        print(suite, "mismatches", rows)
