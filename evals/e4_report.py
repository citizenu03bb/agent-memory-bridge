"""Summarize E4 decisions separately from relation detection."""
import json

from .e4 import ARCHIVE
from .properties_report import table

ARMS = ("current", "review", "oracle")


def edges(row, field, kind):
    return {(a, b) if kind == "supersedes" else tuple(sorted((a, b)))
            for a, b, rel in row[field] if rel == kind}


def detection(rows):
    # A prefix may have multiple queries. Only count newly arrived edges once.
    snapshots = {(r["history"], r["lang"], r["step"]): r for r in rows}
    for kind in ("supersedes", "contradicts"):
        tp = proposed = expected = 0
        for (history, lang, step), r in snapshots.items():
            prev = snapshots.get((history, lang, step-1), {"proposals": [], "gold": []})
            gold = edges(r, "gold", kind) - edges(prev, "gold", kind)
            pred = edges(r, "proposals", kind) - edges(prev, "proposals", kind)
            tp += len(gold & pred)
            proposed += len(pred)
            expected += len(gold)
        yield [kind, tp, proposed, expected, f"{tp/proposed:.1%}" if proposed else "—",
               f"{tp/expected:.1%}" if expected else "—"]


def flags(rows):
    snapshots = {(r["history"], r["lang"], r["step"]): r for r in rows}
    hits = stale = wrong = valid = 0
    for r in snapshots.values():
        old = {b for _, b in edges(r, "gold", "supersedes")}
        flagged = {b for _, b in edges(r, "proposals", "supersedes")}
        live = set(r["notes"]) - old - {i for pair in edges(r, "gold", "contradicts") for i in pair}
        hits += len(old & flagged)
        stale += len(old)
        wrong += len(live & flagged)
        valid += len(live)
    return [hits, stale, wrong, valid]


def outcomes(rows, arm):
    active = [r["arms"][arm] for r in rows if r["expected"]]
    conflicts = [r["arms"][arm] for r in rows if not r["expected"]]
    return [len(active), sum(x["found"] for x in active), sum(x["correct"] for x in active),
            sum(bool(x["exposed"]) for x in active), sum(x["stale_choice"] for x in active),
            len(conflicts), sum(x["correct"] for x in conflicts)]


def report(records):
    main = [r for r in records if not r["reverse"]]
    before = [r for r in main if r["step"] == 1]
    after = [r for r in main if r["step"] > 1]
    print("# E4 · memory obsolescence\n")
    print("Initial decisions correct out of", len(before), "·",
          ", ".join(f"{arm} {outcomes(before, arm)[2]}" for arm in ARMS) + "\n")
    groups = [(key, [r for r in after if key in (r["split"], r["lang"])])
              for key in ("dev", "holdout", "en", "fr")] + [("all", after)]
    print("## Proposed relations per arrival\n")
    table("Group Relation Correct Proposed Gold Precision Recall",
          [[key, *row] for key, rows in groups for row in detection(rows)])
    print("## Review flags per post-arrival note snapshot\n")
    table("Group Stale-flagged Stale Valid-flagged Valid", [[key, *flags(rows)] for key, rows in groups])
    print("## Queries after arrivals\n")
    print("Found requires ID and action together. First requires both at rank one. "
          "Exposed counts queries quoting any obsolete ID. Stale-first counts decisions using one.\n")
    header = "Group Arm Actionable Found First Exposed Stale-first Conflicts Surfaced"
    table(header, [[key, arm, *outcomes(rows, arm)] for key, rows in groups for arm in ARMS])
    print("## Sensitivity to reversing neutral IDs · same queries\n")
    reverse = [r for r in records if r["reverse"] and r["step"] > 1]
    table(header, [["reversed", arm, *outcomes(reverse, arm)] for arm in ARMS])
    print("## Failures by history · primary ordering\n")
    print("Cells count incorrect first decisions including missed disputes, across both languages.\n")
    failures = []
    for name in sorted({r["history"] for r in after}):
        rows = [r for r in after if r["history"] == name]
        failures.append([rows[0]["split"], name, rows[0]["family"], len(rows),
                         *[sum(not r["arms"][a]["correct"] for r in rows) for a in ARMS]])
    table("Split History Family Queries Current Review Oracle", failures)
    print("See [protocol and interpretation](E4.md).")


if __name__ == "__main__":
    report([json.loads(line) for line in ARCHIVE.read_text().splitlines()])
