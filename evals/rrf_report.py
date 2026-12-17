"""Recompute the synthetic RRF results from frozen embeddings. No model access."""
import argparse
import json
from pathlib import Path

from . import e2c, e2c2, rrf


def summarize(archive):
    if archive["inputs"] != {p.name: e2c.sha(p) for p in rrf.INPUTS}:
        raise ValueError("Changed benchmark inputs")
    previous = json.loads(rrf.CAL.read_text())
    if previous["digest"] != archive["digest"] or archive["model"] != e2c2.MODEL:
        raise ValueError("Encoder mismatch")
    fit, thresholds = rrf.calibration()
    if thresholds != archive["cutoffs"]:
        raise ValueError("Thresholds differ from calibration")
    docs, qs = rrf.fresh()
    matrix = archive["matrix"]
    if len(matrix) != len(qs) or any(set(row) != set(docs) or
                                    not all(-1 <= v <= 1 for v in row.values()) for row in matrix):
        raise ValueError("Invalid new score matrix")
    primary = rrf.examples(docs, qs, matrix)
    docs, all_queries = e2c.synthetic()
    val = rrf.examples(docs, e2c2.queries("val"), previous["val"])
    original = json.loads(e2c2.ORIGINAL.read_text())["rows"]
    paraphrases = [r for r in rrf.examples(docs, all_queries, [r["cosine"] for r in original])
                   if r["kind"] == "paraphrase"]
    groups = {"Fresh": primary, "Prior validation": val, "Calibration": fit, "Paraphrase": paraphrases}
    aggregates = {name: rrf.aggregate(rows, thresholds) for name, rows in groups.items()}
    if "history" in archive:
        aggregates["Private"] = archive["history"]
    return aggregates, primary


def passed(result, policy):
    gate = result["gates"][policy]
    return (gate["fp"] <= 1 and gate["wrong"] == 0 and
            gate["correct"] >= result["rankings"]["lexical"]["top1"])


def report(archive):
    groups, primary = summarize(archive)
    print("# RRF and abstention · results\n")
    print("Frozen minimum gaps:", ", ".join(f"{p}={t}" for p,t in archive["cutoffs"].items()))
    print("\n## Ranking before abstention\n")
    print("Only positives contribute. Gains and losses compare top-three hits with dense alone.\n")
    print("| Set | Positives | Method | Top 1 | Top 3 | MRR | Gains | Losses |")
    print("|---|---:|---|---:|---:|---:|---:|---:|")
    for name, results in groups.items():
        for arm in rrf.ARMS:
            m = results["rankings"][arm]
            print(f"| {name} | {results['positives']} | {arm} | {m['top1']} | {m['top3']} | "
                  f"{m['mrr']:.3f} | {m['gains']} | {m['losses']} |")
    print("\n## Returning at most one RRF-60 candidate\n")
    print("Correct, wrong and abstained partition positives. Detail and unrelated are negative returns.\n")
    print("| Set | Policy | Correct | Wrong | Abstained | Detail | Unrelated | False returns | Fresh gate |")
    print("|---|---|---:|---:|---:|---:|---:|---:|---|")
    for name, results in groups.items():
        for policy in rrf.POLICIES:
            g = results["gates"][policy]
            gate = ("PASS" if passed(results, policy) else "FAIL") if name == "Fresh" else "—"
            n = results["negatives"]
            neg = f"{g['missing_detail']} | {g['unrelated']} | {g['fp']}/{n}" if n else "— | — | —"
            print(f"| {name} | {policy} | {g['correct']} | {g['wrong']} | {g['abstained']} | {neg} | {gate} |")
    print("\n## Fresh set · first candidates by intent\n")
    print("IDs follow rrf.tsv. A dash denotes no candidate. The last three columns use the guarded policy.\n")
    print("| Target | Lexical | Dense | RRF | Supported | Missing detail | Unrelated |")
    print("|---|---|---|---|---|---|---|")
    for i in range(0, len(primary), 3):
        topic = primary[i:i + 3]
        pos = topic[0]
        top = [(pos["orders"][arm] or ["—"])[0] for arm in rrf.ARMS[:3]]
        accepted = [r["orders"]["rrf60"][0] if rrf.decision(r, "guarded", archive["cutoffs"]["guarded"])
                    else "—" for r in topic]
        print("| " + " | ".join([pos["gold"], *top, *accepted]) + " |")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, default=rrf.ARCHIVE)
    report(json.loads(parser.parse_args().input.read_text()))
