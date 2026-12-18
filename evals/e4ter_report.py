"""Offline factorial report using the frozen blind decisions."""
import json
from collections import Counter

from . import e4ter as pilot
from . import e4blind_report as blind
from .properties_report import table


def reference():
    data = json.loads(pilot.e4blind.e4bis.ARCHIVE.read_text())
    blind.previous.validate(data)
    rows = data["histories"]
    mapping = pilot.e4blind.order([{"notes": [None]*(1+len(h["events"]))} for h in rows])
    votes = blind.ballots(pilot.e4blind.PUBLIC, False, mapping)
    disputed = [k for k, (a, b) in votes.items() if a != b]
    votes.update(blind.ballots(pilot.e4blind.PUBLIC, True, disputed))
    for k, (h, i, j) in mapping.items():
        rows[h]["events"][j-1]["labels"][i] = votes[k]
    return rows


def real(features, rows, arm):
    replay = []
    errors = 0
    for h, row in zip(features, rows, strict=True):
        events = []
        if pilot.detect(h, "base") != [e["pending"] for e in row["events"]]:
            raise ValueError("E4 bis baseline mismatch")
        for j, (pending, event) in enumerate(zip(pilot.detect(h, arm), row["events"], strict=True), 1):
            if event["same_day"] != [h["day"][j] == t for t in h["day"][:j]]:
                raise ValueError("Day comparison mismatch")
            for a, b, kind in pending:
                if kind == "supersedes" and (a != j or event["labels"][b] != ["replace", "replace"]):
                    errors += 1
            events.append(dict(event, pending=pending))
        replay.append(dict(events=events))
    stats = blind.previous.measure(replay, "both")
    stats["wrong"] = errors
    stats["skip"] = stats["queries"] - stats["reviews"]
    return stats


def decision(events):
    if not events:
        return "skip"
    a, b, kind = events[0]
    if kind == "contradicts":
        return "dispute"
    return "forward" if a > b else "reverse"


def synthetic(controls, arm):
    stats = Counter()
    failures = []
    for case, lang, gold, h in controls:
        pred = decision(pilot.detect(h, arm)[0])
        stats[lang] += pred == gold
        stats["wrong"] += pred in ("forward", "reverse") and pred != gold
        stats["missed"] += gold in ("forward", "reverse") and pred != gold
        stats["alarm"] += gold == "skip" and pred != gold
        if pred != gold:
            failures.append(f"{case}/{lang}={pred}")
    return stats, failures


def legacy():
    """Additional regression check on E4, without inventing sub-day times."""
    for snap in pilot.e4.histories():
        notes = snap["notes"]
        if len(notes) < 2:
            continue
        keys = list(notes)
        index = {k: i for i, k in enumerate(keys)}
        features = pilot.encode([(v, v[:10], v[:10]) for v in notes.values()])
        baseline = [[index[a], index[b], rel] for a, b, rel in pilot.e4.propose(notes)
                    if keys[-1] in (a, b)]
        if pilot.detect(features, "base")[-1] != baseline:
            raise ValueError("Original E4 proposals changed")
        expected = [[index[a], index[b], rel] for a, b, rel in snap["gold"] if keys[-1] in (a, b)]
        yield snap["family"], features, expected


def regression(arm):
    stats = Counter()
    for family, h, expected in legacy():
        edges = pilot.detect(h, arm)[-1]
        stats["total"] += 1
        stats["correct"] += edges == expected
        if edges != expected:
            stats["wrong"] += decision(edges) in ("forward", "reverse")
            stats["error " + family] += 1
    return [arm, stats["correct"], stats["total"], stats["wrong"],
            ", ".join(sorted(k[6:] for k in stats if k.startswith("error "))) or "—"]


def report():
    features = json.loads(pilot.ARCHIVE.read_text())
    rows = reference()
    controls = list(pilot.controls())
    real_rows, control_rows, issues = [], [], []
    for arm in pilot.ARMS:
        s = real(features, rows, arm)
        real_rows.append([arm, *[s[k] for k in ("reviews", "skip", "prompted", "typed", "wrong",
                                               "compatible_flags", "covered")]])
        t, failures = synthetic(controls, arm)
        control_rows.append([arm, t["en"], t["fr"], t["wrong"], t["missed"], t["alarm"]])
        issues.append([arm, ", ".join(failures) or "—"])
    print("# E4 ter · chronology, completion and scope\n")
    print("T = minutes, L = lifecycle, S = scope and property guards. "
          "Each arm replays the same five histories and 11 arrivals.\n")
    print(f"Of {s['new']} newly obsolete notes, prompted counts timely review suggestions and typed counts "
          f"correct replacement directions. Brief remains unchanged. It quotes stale guidance in {s['exposed']} "
          f"queries, including {s['first']} at rank one. Covered counts those first results flagged in time.\n")
    table("Arm Reviews Skipped Prompted Typed Wrong-replacements Compatible-flags Covered", real_rows)
    print("## Synthetic controls · 11 per language\n")
    print("EN and FR count correct decisions. Wrong replacements, missed replacements and unnecessary "
          "reviews on compatible pairs can overlap.\n")
    table("Arm EN FR Wrong-replacements Missed-replacements Compatible-flags", control_rows)
    table("Arm Errors-and-predictions", issues)
    print("## Additional regression check · original E4 arrivals at day resolution\n")
    table("Arm Correct Total Wrong-replacements Missed-families", [regression(a) for a in ("base", "TLS")])
    print("See [protocol and limitations](E4TER.md).")


if __name__ == "__main__":
    report()
