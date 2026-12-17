"""Offline inspection, strict pair scoring and compact archiving for E2 bis."""
import argparse
import json
from pathlib import Path
from statistics import median

from .bis import MODELS, PARTS, ROOT, tasks
from .report import score
from .run import MODELS as BASE, signature
from .scenarios import cases

ARCHIVE = ROOT / "bis-20261217.json"
FIELDS = ("model", "case", "arm", "part", "response", "seconds", "input_tokens", "output_tokens", "stop")


def compact(path, split="pilot"):
    jobs = list(tasks(split))
    index = {(j["case"], j["arm"], j["part"]): j for j in jobs}
    rows = []
    settings = None
    for line in path.read_text().splitlines():
        r = json.loads(line)
        if settings is None:
            settings = r["settings"]
            fingerprint = signature(jobs, settings)
        job = index[r["case"], r["arm"], r["part"]]
        if (settings != r["settings"] or fingerprint != r["fingerprint"] or
                any(r[k] != v for k, v in job.items())):
            raise ValueError("Mixed settings or changed inputs")
        rows.append({k: r[k] for k in FIELDS})
    if not rows:
        raise ValueError("No results")
    return dict(settings=settings, fingerprint=fingerprint, jobs=jobs, rows=rows)


def decode(job, raw):
    """Check the entire field contract, including allowed identifiers."""
    try:
        data = json.loads(raw)
    except ValueError:
        return None
    part = job["part"]
    if not isinstance(data, dict) or set(data) != {part}:
        return None
    value = data[part]
    rule = job["schema"]["properties"][part]
    if part == "answer":
        return value if value in rule["enum"] else None
    if (isinstance(value, list) and len(value) <= rule["maxItems"] and
            all(s in rule["items"].get("enum", []) for s in value)):
        return value
    return None


def paired(archive, split="pilot"):
    jobs = archive["jobs"]
    if signature(jobs, archive["settings"]) != archive["fingerprint"]:
        raise ValueError("Pilot input mismatch")
    lookup = {(j["case"], j["arm"], j["part"]): j for j in jobs}
    design = {(c["id"], arm, p) for c in cases(split) for arm in "ABCD" for p in PARTS}
    if set(lookup) != design or len(lookup) != len(jobs):
        raise ValueError("Unexpected job design")
    expected = {(m, *k) for m in MODELS for k in lookup}
    results = {}
    for row in archive["rows"]:
        key = row["model"], row["case"], row["arm"], row["part"]
        if key not in expected:
            raise ValueError(f"Unexpected or duplicate result {key}")
        expected.remove(key)
        results[key] = row
    if expected:
        raise ValueError(f"{len(expected)} missing results")
    pairs = []
    for model in MODELS:
        for case in cases(split):
            for arm in "ABCD":
                key = model, case["id"], arm
                calls = [results[key + (p,)] for p in PARTS]
                response = {p: decode(lookup[case["id"], arm, p], row["response"])
                            for p, row in zip(PARTS, calls)}
                metrics = score(case, json.dumps(response))
                pairs.append(dict(model=model, case=case["id"], arm=arm, track=case["track"],
                                  hit=lookup[case["id"], arm, "answer"]["hit"],
                                  abstain=response["answer"] == "unknown", **metrics,
                                  **{k: sum(row[k] for row in calls)
                                     for k in ("input_tokens", "output_tokens", "seconds")}))
    return pairs


def table(head, rows):
    print("| " + " | ".join(head.split()) + " |")
    print("|" + "---|" * len(head.split()))
    for values in rows:
        print("| " + " | ".join(map(str, values)) + " |")
    print()


def baseline():
    """Rescore archived E2, even if the current CLI has changed."""
    truth = {c["id"]: c for c in cases("pilot")}
    rows = [json.loads(line) for line in (ROOT / "pilot-20261217.jsonl").read_text().splitlines()]
    expected = {(model, c, arm) for model in BASE for c in truth for arm in "ABCD"}
    for row in rows:
        key = row["model"], row["case"], row["arm"]
        if key not in expected:
            raise ValueError("Invalid E2 baseline")
        expected.remove(key)
        row.update(score(truth[row["case"]], row["response"]))
    if expected:
        raise ValueError("Incomplete E2 baseline")
    return rows


def report(archive, pairs):
    old = baseline()
    print("# E2 bis · 12 paired scenarios per arm\n")
    print("Counts out of 12. Median input, output and seconds sum the two calls per scenario.\n")
    lines, changes, errors, per_case = [], [], [], []
    for model in MODELS:
        m = [r for r in pairs if r["model"] == model]
        for arm in "ABCD":
            part = [r for r in m if r["arm"] == arm]
            counts = [sum(r[k] for r in part) for k in
                      ("valid", "correct", "cited", "both", "wrong_choice", "abstain")]
            medians = [round(median(r[k] for r in part), 2) for k in ("input_tokens", "output_tokens", "seconds")]
            lines.append([model, arm, *counts, *medians])
        for before, after in ("AB", "BC", "CD", "AD"):
            left = [r for r in m if r["arm"] == before]
            right = [r for r in m if r["arm"] == after]
            diffs = [b["correct"] - a["correct"] for a, b in zip(left, right)]
            changes.append([model, before + "→" + after, diffs.count(1), diffs.count(-1)])
        for hit in (True, False):
            group = [r for r in m if r["hit"] == hit]
            errors.append([model, hit, len(group), sum(not r["correct"] for r in group),
                           sum(r["wrong_choice"] for r in group)])
    table("Model Arm Schema Decision Sources Both Wrong Abstain Input Output Seconds", lines)
    print("## Paired decision changes\n")
    table("Model Contrast Gains Losses", changes)
    print("## Decision errors by retrieval proxy\n")
    table("Model Marker-present Cases Errors Wrong-concrete", errors)
    print("## Same-model comparison against E2\n")
    diff = []
    for model in BASE:
        for name, run in [("E2", old), ("E2bis", pairs)]:
            group = [r for r in run if r["model"] == model]
            diff.append([model, name, *[sum(r[k] for r in group)
                                        for k in ("valid", "correct", "cited", "both")]])
    table("Model Pilot Schema/48 Decision/48 Sources/48 Both/48", diff)
    print("## Per case\n\nIn A/B/C/D order, + means both correct, d decision only, s sources only, - neither.\n")
    for case in cases("pilot"):
        cells = []
        for model in MODELS:
            group = [r for r in pairs if r["model"] == model and r["case"] == case["id"]]
            cells.append("".join("+" if r["both"] else "d" if r["correct"] else "s" if r["cited"]
                                 else "-" for r in group))
        per_case.append([case["family"], *cells])
    table("Case " + " ".join(MODELS), per_case)
    rows = archive["rows"]
    print(f"Length stops: {sum(r['stop']=='length' for r in rows)}/{len(rows)}.\n")
    print("~~~json\n" + json.dumps(archive["settings"], indent=2, sort_keys=True) + "\n~~~")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--from-run", type=Path)
    parser.add_argument("--archive", type=Path, default=ARCHIVE)
    args = parser.parse_args()
    data = compact(args.from_run) if args.from_run else json.loads(args.archive.read_text())
    rows = paired(data)
    if args.from_run:
        with args.archive.open("x") as stream:
            json.dump(data, stream, indent=2, ensure_ascii=False)
            stream.write("\n")
    report(data, rows)
