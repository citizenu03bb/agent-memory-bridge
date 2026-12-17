"""Strict, deterministic scoring. Never include a gold answer in a model request."""
import argparse
import json
from pathlib import Path
from statistics import median

from .check import evaluate
from .run import DEFAULT, MODELS, requests, signature
from .scenarios import cases


def score(case, raw):
    try:
        data = json.loads(raw)
    except ValueError:
        data = None
    if not isinstance(data, dict):
        data = {}
    answer, sources = data.get("answer"), data.get("sources")
    valid = answer in case["choices"]
    cited = isinstance(sources, list) and all(isinstance(s, str) for s in sources)
    exact = cited and set(sources) == set(case["required"])
    correct = answer == case["gold"]
    return dict(correct=correct, cited=exact, both=correct and exact, valid_answer=valid, valid=valid and cited,
                wrong_choice=valid and not correct and answer != "unknown")


def read_run(path):
    jobs = {(j["case"], j["arm"]): j for j in requests()}
    expected = {(m, *k) for m in MODELS for k in jobs}
    truth = {c["id"]: c for c in cases("pilot")}
    rows = []
    fingerprints = set()
    for line in path.read_text().splitlines():
        row = json.loads(line)
        key = row["model"], row["case"], row["arm"]
        if key not in expected:
            raise ValueError(f"Unknown or duplicate result: {key}")
        expected.remove(key)
        if row["fingerprint"] != signature(list(jobs.values()), row["settings"]):
            raise ValueError(f"Inputs differ: {key}")
        fingerprints.add(row["fingerprint"])
        if any(row[k] != v for k, v in jobs[key[1:]].items()):
            raise ValueError(f"Scenario changed: {key}")
        rows.append({**row, **score(truth[row["case"]], row["response"])})
    if expected or len(fingerprints) != 1:
        raise ValueError(f"Incomplete or mixed run ({len(expected)} missing)")
    return rows


def report(rows):
    checks = evaluate()
    print("# E1 and E2 synthetic results\n")
    print("## E1 · 48 development cases per arm\n")
    print("| Arm | ID + marker present | Cases flagged |\n|---|---:|---|")
    for arm in "ABCD":
        part = [r for r in checks if r["arm"] == arm]
        flagged = ", ".join(r["case"] for r in part if r["issues"]) or "—"
        print(f"| {arm} | {sum(r['hit'] for r in part)}/48 | {flagged} |")
    print("\n## E2 · 12 paired cases per row\n")
    print("| Model | Arm | Decision | Sources | Both | Schema | Wrong choice | Median input | Median output | Median seconds |")
    print("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for model in MODELS:
        for arm in "ABCD":
            part = [r for r in rows if r["model"] == model and r["arm"] == arm]
            counts = [sum(r[k] for r in part) for k in ("correct", "cited", "both", "valid", "wrong_choice")]
            medians = [round(median(r[k] for r in part), 2) for k in ("input_tokens", "output_tokens", "seconds")]
            print("| " + " | ".join(map(str, [model, arm, *counts, *medians])) + " |")
    print("\n## Output diagnostics\n")
    for model in MODELS:
        part = [r for r in rows if r["model"] == model]
        capped = sum(r["stop"] == "length" for r in part)
        answers = sum(r["valid_answer"] for r in part)
        print(f"- {model} had {answers}/48 readable decisions and {capped}/48 length stops.")
    print("\n## Paired decisions\n")
    print("| Model | Change | Gains | Losses |\n|---|---|---:|---:|")
    for model in MODELS:
        values = {(r["case"], r["arm"]): r["correct"] for r in rows if r["model"] == model}
        for a, b in ("AB", "BC", "CD", "AD"):
            diff = [values[c["id"], b] - values[c["id"], a] for c in cases("pilot")]
            print(f"| {model} | {a} → {b} | {diff.count(1)} | {diff.count(-1)} |")
    print("\n## Per-case decisions\n")
    print("Each string follows A/B/C/D. Y = correct, N = wrong, ? = missing or invalid answer.\n")
    print("| Case | " + " | ".join(MODELS) + " |\n|---|---|---|")
    for case in cases("pilot"):
        cells = []
        for model in MODELS:
            group = [r for r in rows if r["case"] == case["id"] and r["model"] == model]
            cells.append("".join("Y" if r["correct"] else "N" if r["valid_answer"] else "?"
                                 for r in sorted(group, key=lambda x: x["arm"])))
        print("| " + " | ".join([case["id"], *cells]) + " |")
    print("\nSettings and model digests\n\n```json")
    print(json.dumps(rows[0]["settings"], sort_keys=True, indent=2))
    print("```")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, default=DEFAULT)
    report(read_run(parser.parse_args().input))
