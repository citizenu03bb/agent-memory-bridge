"""Recompute E2c follow-up calibration and synthetic results without model access."""
import argparse
import json
from pathlib import Path

from . import e2c
from .e2c2 import ARMS, DATA, ORIGINAL, ROOT, aggregate, calibrate, compare, queries


def validate(data):
    docs, _ = e2c.synthetic()
    if data["inputs"] != {p.name: e2c.sha(p) for p in (DATA, ORIGINAL, ROOT / "e2c.tsv")}:
        raise ValueError("Inputs changed")
    if data["digest"] != json.loads(ORIGINAL.read_text())["encoder"]["digest"]:
        raise ValueError("Unexpected encoder")
    for split in ("cal", "val"):
        if len(data[split]) != len(queries(split)):
            raise ValueError("Incomplete scores")
        for scores in data[split]:
            if set(scores) != set(docs) or not all(-1 <= v <= 1 for v in scores.values()):
                raise ValueError("Invalid similarity matrix")
    threshold, sweep = calibrate(queries("cal"), data["cal"])
    if threshold != data["threshold"] or sweep != data["sweep"]:
        raise ValueError("Calibration mismatch")


def table(title, counts, positives, negatives):
    print(f"## {title} · {positives} positives, {negatives} negatives\n")
    print("| Ranker | Top 1 | Top 3 | MRR | False returns | Gains | Losses |")
    print("|---|---:|---:|---:|---:|---:|---:|")
    for key, label in zip(ARMS, ["ASCII", "French-aware", "Gemma 0.40", "Gemma calibrated"], strict=True):
        m = counts[key]
        fp = m["fp"] if negatives else "—"
        print(f"| {label} | {m['top1']} | {m['top3']} | {m['mrr']:.3f} | {fp} | {m['gains']} | {m['losses']} |")
    print()


def report(data):
    validate(data)
    threshold = data["threshold"]
    docs, original = e2c.synthetic()
    print("# E2c follow-up · candidate retrieval\n")
    print(f"Frozen cosine threshold: {threshold}. Gains and losses compare top-three hits with French-aware TF-IDF.\n")
    for split, name in (("cal", "Calibration"), ("val", "Validation")):
        rows = compare(docs, queries(split), data[split], threshold)
        stats = aggregate(rows)
        table(name, stats, 12, 24)
        if split == "val":
            passed = stats["selected"]["fp"] <= 1 and stats["selected"]["top3"] >= stats["new"]["top3"]
            print("Validation gate:", "PASS" if passed else "FAIL")
            print()
            for kind in ("missing_detail", "unrelated"):
                subset = [r for r in rows if r["kind"] == kind]
                print(f"- {kind}: {aggregate(subset)['selected']['fp']}/{len(subset)} false returns.")
            print()
    matrix = [r["cosine"] for r in json.loads(ORIGINAL.read_text())["rows"]]
    table("Original E2c questions", aggregate(compare(docs, original, matrix, threshold)), 48, 12)
    if "history" in data:
        h = data["history"]
        table(f"Private aggregate · {h['notes']} neutral notes", h["scores"], h["queries"], 0)
        diag = h["diagnostic"]
        print("Exploratory historical check with no cutoff\n")
        print(f"- Top one: {diag['no_cutoff']['top1']}/{h['queries']}.")
        print(f"- Top three: {diag['no_cutoff']['top3']}/{h['queries']}.")
        print(f"- Highest target similarity: {diag['max_gold']}.")
        print(f"- Nonempty results at the calibrated threshold: {diag['nonempty']}/{h['queries']}.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, default=ROOT / "e2c2.json")
    report(json.loads(parser.parse_args().input.read_text()))
