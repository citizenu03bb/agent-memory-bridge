"""Offline bilingual transfer analysis with paired model outcomes."""
import argparse
from itertools import combinations
import json
from pathlib import Path

from . import properties_report as ref
from . import temporal_binary_report as qwen
from . import transfer as t


def evaluate(archives):
    configs = t.configs()
    if set(archives) != set(configs):
        raise ValueError("Unexpected model set")
    result = {}
    for model, cfg in configs.items():
        calls = t.screen.validate(archives[model], t.jobs(), cfg)
        result[model] = [dict(c, gate=calls[c["id"]], decision=qwen.decode(calls[c["id"]]["response"]))
                         for c in t.cases()]
    return result


def metrics(rows):
    tp, _, bad_pos, _, tn, bad_neg = qwen.confusion(rows)
    groups = {k: [r for r in rows if r["kind"] == k] for k in ("missing", "competing")}
    rejects = [qwen.confusion(group)[4] for group in groups.values()]
    decisions = {(r["topic"], r["specific"]): r["decision"] for r in rows}
    pairs = sum(decisions[k, True] is True and decisions[k, False] is False for k, side in decisions if side)
    passed = tp >= 23 and min(rejects) >= 9 and pairs >= 18
    return [tp, tn, *rejects, bad_pos + bad_neg, round(100 * (tp + tn) / 48, 2),
            pairs, "PASS" if passed else "FAIL"]


def report(archives):
    results = evaluate(archives)
    summary, resources, comparisons, errors, kinds = [], [], [], [], []
    for lang in ("en", "fr"):
        by_model = {name: [r for r in rows if r["lang"] == lang] for name, rows in results.items()}
        for name, rows in by_model.items():
            summary.append([lang, name, *metrics(rows)])
            for kind in ("missing", "competing"):
                group = [r for r in rows if r["kind"] == kind]
                kinds.append([lang, name, kind, *qwen.confusion(group)])
            resources.append([lang, name, len(rows), sum(r["gate"]["stop"] == "length" for r in rows),
                              *[round(sum(r["gate"][k] for r in rows), 2)
                                for k in ("input_tokens", "output_tokens", "seconds")]])
        for a, b in combinations(by_model, 2):
            for target in (True, False):
                pairs = [(x, y) for x, y in zip(by_model[a], by_model[b], strict=True) if x["specific"] == target]
                comparisons.append([lang, a, b, "specific" if target else "ambiguous", *t.study.models.wins(pairs)])
        for group in zip(*by_model.values(), strict=True):
            if any(r["decision"] != r["specific"] for r in group):
                errors.append([group[0]["id"], group[0]["kind"], group[0]["specific"],
                               *[r["decision"] for r in group]])
    print("# Bilingual transfer · 24 new situations per language\n")
    print("## Binary decisions\n")
    ref.table("Lang Model Pass/24 Reject/24 Missing/12 Competing/12 Invalid Balanced-% Pairs/24 Target", summary)
    ref.table("Lang Model Type Specific-pass Specific-reject Specific-invalid Ambig-pass Ambig-reject Ambig-invalid", kinds)
    print("## Paired decisions on the same questions\n")
    ref.table("Lang A B Target Both-correct A-only B-only Both-wrong", comparisons)
    agreement = []
    for name, rows in results.items():
        by_key = {(r["lang"], r["topic"], r["specific"]): r["decision"] for r in rows}
        same = sum(value is not None and value is by_key["fr", topic, target]
                   for (lang, topic, target), value in by_key.items() if lang == "en")
        agreement.append([name, same])
    print("## Same valid decision across translations (including shared mistakes)\n")
    ref.table("Model Agreement/48", agreement)
    print("## Resource totals\n")
    ref.table("Lang Model Calls Capped Input-tokens Output-tokens Seconds", resources)
    print("## Errors in any model\n")
    ref.table("ID Type Should-pass " + " ".join(results), errors)
    for name in results:
        cfg = archives[name]["settings"]
        print("Model", cfg["model"], "· Ollama", cfg["ollama"], "· Digest", cfg["digest"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--from-runs", type=Path)
    parser.add_argument("--archive", type=Path, default=t.ARCHIVE)
    args = parser.parse_args()
    if args.from_runs:
        data = {k: ref.compact(t.path_for(args.from_runs, k), t.jobs()) for k in t.configs()}
    else:
        data = json.loads(args.archive.read_text())
    report(data)
    if args.from_runs:
        with args.archive.open("x") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
            f.write("\n")
