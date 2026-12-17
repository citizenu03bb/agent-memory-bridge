"""Paired model comparison with frozen Qwen downstream outcomes."""
import argparse
import json
from pathlib import Path

from . import binary_models as pilot
from . import properties_report as ref
from . import temporal_binary_report as qwen

ARCHIVE = pilot.p.ROOT / "binary_models.json"


def evaluate(data):
    previous = json.loads(qwen.ARCHIVE.read_text())
    baseline = qwen.evaluate(previous)
    cfg = pilot.config(previous, data["settings"]["digest"])
    if (data["jobs"] != previous["jobs"] or data["settings"] != cfg
            or data["fingerprint"] != pilot.p.signature(data["jobs"], cfg)):
        raise ValueError("Unexpected inputs or settings")
    calls = {r["id"]: r for r in data["rows"]}
    if len(calls) != len(data["rows"]) or set(calls) != {r["id"] for r in baseline}:
        raise ValueError("Missing, duplicate or unexpected calls")
    pairs = []
    for row in baseline:
        call = calls[row["id"]]
        pairs.append((row, dict(row, gate=call, decision=qwen.decode(call["response"]))))
    return pairs


def wins(pairs):
    results = [(a["specific"] == a["decision"], b["specific"] == b["decision"]) for a, b in pairs]
    return [results.count(key) for key in ((True, True), (True, False), (False, True), (False, False))]


def report(data):
    pairs = evaluate(data)
    scores, comparisons, details, decisions, costs, errors = [], [], [], [], [], []
    for lang in ("en", "fr"):
        group = [(a, b) for a, b in pairs if a["lang"] == lang]
        for target in (True, False):
            subset = [(a, b) for a, b in group if a["specific"] == target]
            comparisons.append([lang, "specific" if target else "ambiguous", *wins(subset)])
        for i, name in enumerate(("Qwen", "Gemma")):
            rows = [pair[i] for pair in group]
            scores.append([lang, name, *qwen.metrics(rows), sum(r["gate"]["stop"] == "length" for r in rows)])
            for cohort in ("prior", "fresh"):
                selected = [r for r in rows if r["cohort"] == cohort]
                details.append([lang, name, cohort, *qwen.confusion(selected)])
            for arm in ("rule", "gloss"):
                decisions.append([lang, name, arm, *qwen.replay(rows, arm)])
                costs.append([lang, name, arm, *qwen.costs(rows, arm)])
        for a, b in group:
            if a["decision"] != a["specific"] or b["decision"] != b["specific"]:
                errors.append([a["id"], a["specific"], a["decision"], b["decision"], a["rule"]["exact"]])
    print("# Independent temporal decision · Qwen 3 4B and Gemma 4 E4B\n")
    print("## Binary decision\n")
    ref.table("Lang Model Pass/48 Reject/8 Invalid Balanced-% Matched/4 Gate Capped", scores)
    print("## Paired correctness\n")
    ref.table("Lang Target Both-correct Qwen-only Gemma-only Both-wrong", comparisons)
    print("Prior and fresh are historical labels. Both models see exactly the same questions.\n")
    ref.table("Lang Model Set Specific-pass Specific-reject Specific-invalid Ambig-pass Ambig-reject Ambig-invalid", details)
    print("## Conditional replay with fixed Qwen extractors\n")
    print("Exact, lost and prevented counts concern specific questions. Unknown and guess counts concern ambiguous questions.\n")
    ref.table("Lang Model Extractor Direct-exact Gated-exact Lost Wrong-prevented Direct-unknown Direct-guesses Gated-guesses", decisions)
    print("## Estimated sequential costs\n")
    print("Gate calls are shared by both simulations. Totals include only passed extractions and exclude switching overhead.\n")
    ref.table("Lang Model Extractor Gates Kept In-direct In-gate In-total In-delta Out-direct Out-gate Out-total Out-delta "
              "Sec-direct Sec-gate Sec-total Sec-delta", costs)
    print("## Errors in either gate\n")
    ref.table("ID Should-pass Qwen Gemma Archived-rule-exact", errors)
    for cfg in (json.loads(qwen.ARCHIVE.read_text())["settings"], data["settings"]):
        print("Model", cfg["model"], "· Ollama", cfg["ollama"], "· Digest", cfg["digest"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--from-run", type=Path)
    parser.add_argument("--archive", type=Path, default=ARCHIVE)
    args = parser.parse_args()
    data = ref.compact(args.from_run, qwen.pilot.jobs()) if args.from_run else json.loads(args.archive.read_text())
    report(data)
    if args.from_run:
        with args.archive.open("x") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
            f.write("\n")
