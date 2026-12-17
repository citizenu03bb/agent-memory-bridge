"""Reproduce the three-way pilot using identical downstream simulations."""
import argparse
import json
from pathlib import Path

from . import binary_transfer as study
from . import properties_report as ref
from . import temporal_binary_report as qwen


def validate(data, jobs, cfg):
    if (data["jobs"] != jobs or data["settings"] != cfg
            or data["fingerprint"] != study.p.signature(jobs, cfg)):
        raise ValueError("Unexpected inputs or settings")
    calls = {r["id"]: r for r in data["rows"]}
    if len(calls) != len(data["rows"]) or set(calls) != {j["id"] for j in jobs}:
        raise ValueError("Missing, duplicate or unexpected calls")
    return calls


def evaluate(data):
    previous = json.loads(qwen.ARCHIVE.read_text())
    pairs = study.models.evaluate(json.loads(study.models.ARCHIVE.read_text()))
    calls = validate(data, previous["jobs"], study.screen_config(previous))
    rows = {"Qwen": [], "Gemma": [], "Ministral": []}
    for a, b in pairs:
        call = calls[a["id"]]
        rows["Qwen"].append(a)
        rows["Gemma"].append(b)
        rows["Ministral"].append(dict(a, gate=call, decision=qwen.decode(call["response"])))
    return rows


def mean_balanced(rows):
    recalls = []
    for lang in ("en", "fr"):
        for target in (True, False):
            group = [r for r in rows if r["lang"] == lang and r["specific"] == target]
            recalls.append(sum(r["decision"] is target for r in group) / len(group))
    return 100 * sum(recalls) / len(recalls)


def eligible(rows):
    mini = rows["Ministral"]
    valid = sum(r["decision"] is not None for r in mini) / len(mini)
    floor = min(mean_balanced(rows[k]) for k in ("Qwen", "Gemma")) - 5
    return valid >= .95 and mean_balanced(mini) >= floor


def report(data):
    rows = evaluate(data)
    scores, details, decisions, costs, paired = [], [], [], [], []
    for lang in ("en", "fr"):
        for name, items in rows.items():
            group = [r for r in items if r["lang"] == lang]
            scores.append([lang, name, *qwen.metrics(group), sum(r["gate"]["stop"] == "length" for r in group)])
            for cohort in ("prior", "fresh"):
                details.append([lang, name, cohort, *qwen.confusion([r for r in group if r["cohort"] == cohort])])
            for arm in ("rule", "gloss"):
                decisions.append([lang, name, arm, *qwen.replay(group, arm)])
                costs.append([lang, name, arm, *qwen.costs(group, arm)])
            if name != "Ministral":
                pairs = [(a, b) for a, b in zip(items, rows["Ministral"], strict=True) if a["lang"] == lang]
                paired.append([lang, name, *study.models.wins(pairs)])
    print("# Ministral screening · frozen 112 questions\n")
    ref.table("Model Valid Mean-balanced-%", [[k, sum(r["decision"] is not None for r in v),
                                               round(mean_balanced(v), 3)] for k, v in rows.items()])
    print(f"Include Ministral in transfer: {eligible(rows)}\n")
    ref.table("Lang Model Pass/48 Reject/8 Invalid Balanced-% Matched/4 Gate Capped", scores)
    ref.table("Lang Reference Both-correct Reference-only Ministral-only Both-wrong", paired)
    ref.table("Lang Model Set Specific-pass Specific-reject Specific-invalid Ambig-pass Ambig-reject Ambig-invalid", details)
    print("## Fixed Qwen extractors and estimated costs\n")
    ref.table("Lang Model Extractor Direct-exact Gated-exact Lost Wrong-prevented Direct-unknown Direct-guesses Gated-guesses", decisions)
    ref.table("Lang Model Extractor Gates Kept In-direct In-gate In-total In-delta Out-direct Out-gate Out-total Out-delta "
              "Sec-direct Sec-gate Sec-total Sec-delta", costs)
    print("Ministral digest", study.DIGEST)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--from-run", type=Path)
    parser.add_argument("--archive", type=Path, default=study.SCREEN)
    args = parser.parse_args()
    data = ref.compact(args.from_run, qwen.pilot.jobs()) if args.from_run else json.loads(args.archive.read_text())
    report(data)
    if args.from_run:
        with args.archive.open("x") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
            f.write("\n")
