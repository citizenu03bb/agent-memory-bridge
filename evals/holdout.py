"""One-time reserved E1 and E2 bis validation and offline replay."""
import argparse
import json
from pathlib import Path
from statistics import median

from . import bis, bis_report, check

ARCHIVE = bis.ROOT / "holdout.json"


def report(data):
    archive = data["bis"]
    if archive["jobs"] != list(bis.tasks("holdout")) or data["checks"] != check.evaluate("holdout"):
        raise ValueError("Reserved inputs changed")
    if any(row["issues"] for row in data["checks"]):
        raise ValueError("Failed E1 checks")
    settings = json.loads(bis_report.ARCHIVE.read_text())["settings"]
    if archive["settings"] != {**settings, "bridge": archive["settings"]["bridge"]}:
        raise ValueError("Model or protocol mismatch")
    pairs = bis_report.paired(archive, "holdout")
    print("# Reserved validation · 12 scenarios per arm\n")
    print("## E1 · retrieval proxy and guards\n")
    retrieval = []
    for arm in "ABCD":
        rows = [r for r in data["checks"] if r["arm"] == arm]
        missing = [r["case"] for r in rows if not r["hit"]]
        retrieval.append([arm, len(rows) - len(missing), sum(len(r["issues"]) for r in rows),
                          max(r["bytes"] for r in rows), ", ".join(missing) or "—"])
    bis_report.table("Arm Hits Issues Max-bytes Missing-marker-or-ID", retrieval)
    print("## E2 bis · independent decisions and citations\n")
    print("Medians sum the two calls per scenario. Wrong counts incorrect concrete choices. "
          "Abstentions include correct unknown answers.\n")
    scores, changes = [], []
    for model in bis.MODELS:
        groups = {}
        for arm in "ABCD":
            rows = [r for r in pairs if r["model"] == model and r["arm"] == arm]
            groups[arm] = {r["case"]: r for r in rows}
            scores.append([model, arm, *[sum(r[k] for r in rows) for k in
                           ("valid", "correct", "cited", "both", "wrong_choice", "abstain")],
                           *[round(median(r[k] for r in rows), 2) for k in ("input_tokens", "output_tokens", "seconds")]])
        for a, b in ("AD", "CD"):
            diff = [groups[b][key]["correct"] - row["correct"] for key, row in groups[a].items()]
            changes.append([model, a + "→" + b, diff.count(1), diff.count(-1)])
    bis_report.table("Model Arm Schema Decision Sources Both Wrong Abstain Input Output Seconds", scores)
    bis_report.table("Model Arms Gains Losses", changes)
    print("Capped calls", sum(r["stop"] == "length" for r in archive["rows"]))
    print("\nBridge source tree", archive["settings"]["bridge"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--collect", type=Path)
    parser.add_argument("--archive", type=Path, default=ARCHIVE)
    parser.add_argument("--run", type=Path)
    args = parser.parse_args()
    if args.run:
        bis.run(args.run, "holdout")
    else:
        data = (dict(checks=check.evaluate("holdout"), bis=bis_report.compact(args.collect, "holdout"))
                if args.collect else json.loads(args.archive.read_text()))
        report(data)
        if args.collect:
            with args.archive.open("x") as f:
                json.dump(data, f, indent=2)
                f.write("\n")
