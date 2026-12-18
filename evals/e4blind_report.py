"""Audit frozen blind ballots and rescore archived E4 bis snapshots."""
from collections import Counter
import json

from . import e4blind as pilot
from . import e4bis_report as previous
from .properties_report import table


def ballots(folder, second, keys):
    suffix = "2" if second else ""
    manifest = json.loads((folder / f"freeze{suffix}.json").read_text())
    rows = []
    for agent in ("A", "B"):
        name = agent + suffix
        path = folder / f"{name}.json"
        if pilot.digest(path) != manifest[name]:
            raise ValueError(f"Changed ballot {name}")
        data = json.loads(path.read_text())
        pilot.validate(data, keys)
        rows.append(data)
    return {k: [row[k][0] for row in rows] for k in keys}


def agreement(votes):
    counts = Counter(tuple(pair) for pair in votes.values())
    n = len(votes)
    correct = sum(counts[x, x] for x in pilot.e4bis.LABELS)
    a, b = (Counter(pair[i] for pair in votes.values()) for i in range(2))
    chance = sum(a[x]*b[x] for x in a)
    kappa = (correct*n - chance)/(n*n - chance) if n*n != chance else None
    return counts, correct, kappa


def rescore(histories, mapping, votes):
    # Copy only the queue and ranks. The original annotation arrays are discarded.
    rows = []
    for history in histories:
        events = [dict(e, labels=[None]*j) for j, e in enumerate(history["events"], 1)]
        rows.append(dict(lang=history["lang"], events=events))
    for k, (h, i, j) in mapping.items():
        rows[h]["events"][j-1]["labels"][i] = votes[k]
    return previous.measure(rows, "both")


def report():
    data = json.loads(pilot.e4bis.ARCHIVE.read_text())
    previous.validate(data)
    rows = data["histories"]
    mapping = pilot.order([{"notes": [None]*(1+len(h["events"]))} for h in rows])
    initial = ballots(pilot.PUBLIC, False, mapping)
    disputed = [k for k, (a, b) in initial.items() if a != b]
    reviewed = ballots(pilot.PUBLIC, True, disputed)
    final = initial | reviewed
    matrix, same, kappa = agreement(initial)
    print("# E4 bis · independent blind assessment\n")
    print(f"Initial agreement {same}/{len(mapping)} ({same/len(mapping):.1%}). "
          f"Unweighted Cohen’s kappa {kappa:.3f}. Rows are A, columns B.\n")
    labels = pilot.e4bis.LABELS
    table("A/B " + " ".join(labels), [[a, *[matrix[a, b] for b in labels]] for a in labels])
    print("## Source review\n")
    table("Pair A B A2 B2", [[k, *initial[k], *reviewed[k]] for k in disputed])
    print(f"After review {agreement(final)[1]}/{len(mapping)} agreements. Human decisions 0.\n")
    print("## Unchanged E4 bis queue and brief\n")
    scores = [(key, rescore(rows, mapping, votes)) for key, votes in (("initial", initial), ("reviewed", final))]
    for fields in ("scored replace same_day_replace compatible conflict reviews unscored compatible_flags",
                   "new prompted typed queries exposed first covered unknown"):
        table("Round " + fields, [[key, *[s[k] for k in fields.split()]] for key, s in scores])
    print("See [protocol and limitations](E4BLIND.md).")


if __name__ == "__main__":
    report()
