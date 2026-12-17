"""Reproduce the paired glossary report without inference."""
import argparse
import json
from pathlib import Path

from . import glossary as g
from . import properties_report as ref
from . import temporal_report as baseline

ARCHIVE = g.t.p.ROOT / "glossary.json"


def evaluate(data):
    prior = json.loads(baseline.ARCHIVE.read_text())
    baseline.evaluate(prior)
    cfg = g.config(prior["settings"])
    jobs = g.jobs()
    if (data["jobs"] != jobs or data["settings"] != cfg
            or data["fingerprint"] != g.t.p.signature(jobs, cfg)):
        raise ValueError("Unexpected inputs or settings")
    calls = {r["id"]: r for r in data["rows"]}
    if len(calls) != len(data["rows"]) or set(calls) != {j["id"] for j in jobs}:
        raise ValueError("Missing, duplicate or unexpected calls")
    calls.update({r["id"] + "-base": r for r in prior["rows"]})
    return [tuple(baseline.score(c, calls[c["id"] + "-" + arm]) for arm in ("base", "gloss"))
            for c in g.cases()]


def changes(pairs):
    return [sum(a["exact"] for a, _ in pairs), sum(b["exact"] for _, b in pairs),
            sum(not a["exact"] and b["exact"] for a, b in pairs),
            sum(a["exact"] and not b["exact"] for a, b in pairs)]


def report(data):
    pairs = evaluate(data)
    scores, fields, costs, breakdown, gates, errors = [], [], [], [], [], []
    for lang in ("en", "fr"):
        groups = {name: [(a, b) for a, b in pairs if a["lang"] == lang and a["group"] == name]
                  for name in ("original", "specific", "ambiguous")}
        for name, group in groups.items():
            scores.append([lang, name, len(group), *changes(group)])
            for a, b in group:
                if name != "original" and not (a["exact"] and b["exact"]):
                    errors.append([a["id"].removesuffix("-base"), a["prop"], a["pred"], b["pred"]])
        for key in (*g.t.TEMPLATES, *g.t.STYLES):
            subset = [(a, b) for a, b in groups["original"] if key in (a["prop"], a["style"])]
            breakdown.append([lang, key, len(subset), *changes(subset)])
        for i, arm in enumerate(("base", "gloss")):
            by_group = {k: [pair[i] for pair in v] for k, v in groups.items()}
            for name, rows in by_group.items():
                fields.append([lang, name, arm, len(rows), sum(r["valid"] for r in rows),
                               sum(r["prop"] == r["pred"] for r in rows), sum(r["unit_ok"] for r in rows),
                               sum(r["pred"] == "unknown" for r in rows),
                               sum(r["pred"] == "duration" and r["prop"] != "duration" for r in rows)])
                costs.append([lang, name, arm, sum(r["stop"] == "length" for r in rows),
                              *[round(sum(r[k] for r in rows), 2)
                                for k in ("input_tokens", "output_tokens", "seconds")]])
            triples, wrong, gate = baseline.summary(by_group["original"])
            passed = (gate == "PASS" and sum(r["exact"] for r in by_group["specific"]) >= 7
                      and sum(r["exact"] for r in by_group["ambiguous"]) >= 3)
            gates.append([lang, arm, triples, wrong, gate, "PASS" if passed else "FAIL"])
    print("# Temporal glossary · Qwen 4B\n")
    print("## Exact property and unit by question\n")
    print("Gains and losses are paired against base. Ambiguous questions require unknown plus the given unit.\n")
    ref.table("Lang Set N Base Gloss Gains Losses", scores)
    print("## Original questions by property and wording\n")
    ref.table("Lang Group N Base Gloss Gains Losses", breakdown)
    print("## Triple stability and development gates\n")
    ref.table("Lang Arm Correct/12 Same-wrong/12 Original Overall", gates)
    print("## Fields and abstentions\n")
    ref.table("Lang Set Arm N Valid Property Unit Abstentions Wrong-duration", fields)
    print("## New questions with errors in either arm\n")
    ref.table("ID Target-property Base-property Gloss-property", errors)
    print("## Inference totals by set\n")
    print("Original baseline timings come from the earlier run. Fresh controls and treatments were interleaved.\n")
    ref.table("Lang Set Arm Capped Input-tokens Output-tokens Seconds", costs)
    cfg = data["settings"]
    print("Model", cfg["model"], "· Ollama", cfg["ollama"], "· Digest", cfg["digest"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--from-run", type=Path)
    parser.add_argument("--archive", type=Path, default=ARCHIVE)
    args = parser.parse_args()
    data = ref.compact(args.from_run, g.jobs()) if args.from_run else json.loads(args.archive.read_text())
    report(data)
    if args.from_run:
        with args.archive.open("x") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
            f.write("\n")
