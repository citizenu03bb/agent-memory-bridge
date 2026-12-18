"""Model-free paired evaluation of explicit temporal abstention."""
import argparse
import json
from math import fsum
from pathlib import Path

from . import properties_report as ref
from . import temporal_rule as pilot

ARCHIVE = pilot.p.ROOT / "temporal_rule.json"


def evaluate(data):
    previous = json.loads(pilot.prior.ARCHIVE.read_text())
    pilot.prior.evaluate(previous)
    jobs = pilot.jobs()
    cfg = pilot.config(previous["settings"])
    if (data["jobs"] != jobs or data["settings"] != cfg
            or data["fingerprint"] != pilot.p.signature(jobs, cfg)):
        raise ValueError("Unexpected inputs or settings")
    calls = {r["id"]: r for r in data["rows"]}
    if len(calls) != len(data["rows"]) or set(calls) != {j["id"] for j in jobs}:
        raise ValueError("Missing, duplicate or unexpected calls")
    calls.update({r["id"]: r for r in previous["rows"] if r["id"].endswith("-gloss")})
    return [tuple(pilot.g.baseline.score(c, calls[c["id"] + "-" + arm])
                  for arm in ("gloss", "rule")) for c in pilot.cases()]


def metrics(pairs):
    fresh = [pair for pair in pairs if pair[0]["cohort"] == "fresh"]
    totals = []
    for arm in (0, 1):
        outcomes = {(r["topic"], r["prop"] == "unknown"): r["exact"]
                    for r in (pair[arm] for pair in fresh)}
        totals.append(sum(outcomes[k, True] and outcomes[k, False] for k, flag in outcomes if flag))
    losses = sum(a["exact"] and not b["exact"] for a, b in pairs if a["prop"] != "unknown")
    enough = all(sum(b["exact"] for a, b in pairs if a["cohort"] == cohort
                     and a["prop"] == "unknown") >= 3 for cohort in ("prior", "fresh"))
    passed = enough and not losses and totals[1] >= 3
    return [*totals, losses, "PASS" if passed else "FAIL"]


def report(data):
    pairs = evaluate(data)
    scores, fields, costs, gates, differences = [], [], [], [], []
    for lang in ("en", "fr"):
        subset = [(a, b) for a, b in pairs if a["lang"] == lang]
        gates.append([lang, *metrics(subset)])
        for cohort in ("prior", "fresh"):
            selected = [(a, b) for a, b in subset if a["cohort"] == cohort]
            for i, arm in enumerate(("gloss", "rule")):
                rows = [pair[i] for pair in selected]
                costs.append([lang, cohort, arm, len(rows), sum(r["stop"] == "length" for r in rows),
                              *[round((fsum if k == "seconds" else sum)(r[k] for r in rows), 2)
                                for k in ("input_tokens", "output_tokens", "seconds")]])
            for ambiguous, label in ((False, "specific"), (True, "ambiguous")):
                group = [(a, b) for a, b in selected if (a["prop"] == "unknown") == ambiguous]
                scores.append([lang, cohort, label, len(group), *pilot.prior.changes(group)])
                for i, arm in enumerate(("gloss", "rule")):
                    rows = [pair[i] for pair in group]
                    fields.append([lang, cohort, label, arm, len(rows), sum(r["valid"] for r in rows),
                                   sum(r["unit_ok"] for r in rows), sum(r["pred"] == "unknown" for r in rows),
                                   sum(r["valid"] and r["pred"] not in ("unknown", r["prop"]) for r in rows)])
        for a, b in subset:
            if a["exact"] != b["exact"]:
                differences.append([a["id"].removesuffix("-gloss"), a["prop"], a["pred"], b["pred"],
                                    a["unit_ok"], b["unit_ok"]])
    print("# Temporal abstention rule · Qwen 4B\n")
    print("## Exact property and unit\n")
    print("Ambiguous items require unknown plus the given unit. Gains and losses compare the same questions.\n")
    ref.table("Lang Set Target N Gloss Rule Gains Losses", scores)
    print("## Fresh pairs and incremental gate\n")
    print("Pairs require both members correct. Specific losses include both sets.\n")
    ref.table("Lang Gloss-pairs/4 Rule-pairs/4 Specific-losses Gate", gates)
    print("## Response diagnostics\n")
    print("Abstentions count valid unknown properties. Wrong guesses count valid incorrect non-unknown properties.\n")
    ref.table("Lang Set Target Arm N Valid Unit Abstentions Wrong-guesses", fields)
    print("## Changes in exact correctness\n")
    ref.table("Question Target Gloss Rule Gloss-unit-ok Rule-unit-ok", differences)
    print("## Resource totals\n")
    print("Prior glossary controls were timed in a previous run. Fresh controls were interleaved with treatments.\n")
    ref.table("Lang Set Arm Calls Capped Input-tokens Output-tokens Seconds", costs)
    cfg = data["settings"]
    print("Model", cfg["model"], "· Ollama", cfg["ollama"], "· Digest", cfg["digest"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--from-run", type=Path)
    parser.add_argument("--archive", type=Path, default=ARCHIVE)
    args = parser.parse_args()
    data = ref.compact(args.from_run, pilot.jobs()) if args.from_run else json.loads(args.archive.read_text())
    report(data)
    if args.from_run:
        with args.archive.open("x") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
            f.write("\n")
