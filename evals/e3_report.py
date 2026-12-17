"""Rescore E3 from question-free archives. Optional source-level verification."""
import argparse
from collections import Counter
import json
from math import comb
from pathlib import Path

from . import e3
from .properties_report import compact, table

MODELS = ("Qwen", "Gemma")


def decode(raw):
    try:
        fields = json.loads(raw)
    except ValueError:
        return None
    if isinstance(fields, dict) and set(fields) == {"positive"} and type(fields["positive"]) is bool:
        return fields["positive"]
    return None


def manifest(items):
    return [{k: r[k] for k in ("id", "label", "rule")} for r in items]


def collect(folder):
    e3.sources(folder)
    data = {}
    configs = e3.t.configs()
    for task in e3.TASKS:
        items = e3.sample(folder, task)
        inputs = e3.jobs(items, task)
        data[task] = dict(items=manifest(items), instruction=e3.TASKS[task])
        for name in MODELS:
            run = compact(folder / f"{task}-{name}.jsonl", inputs)
            if run.pop("jobs") != inputs or run["settings"] != e3.config(configs[name], task):
                raise ValueError("Unexpected model or settings")
            data[task][name] = run
    return data


def validate(data, folder=None):
    if folder:
        e3.sources(folder)
    configs = e3.t.configs()
    for task in e3.TASKS:
        group = data[task]
        rows = group["items"]
        ids = {x["id"] for x in rows}
        expected = {1: 25, 2: 25, 3: 25, 4: 25} if task == "clariq" else {0: 50, 1: 50}
        if (len(ids) != 100 or Counter(x["label"] for x in rows) != expected
                or group["instruction"] != e3.TASKS[task] or any(type(x["rule"]) is not bool for x in rows)):
            raise ValueError("Unexpected sample")
        if folder:
            original = e3.sample(folder, task)
            if manifest(original) != rows:
                raise ValueError("Changed source manifest")
        for model in MODELS:
            run = group[model]
            if run["settings"] != e3.config(configs[model], task):
                raise ValueError("Changed configuration")
            if len(run["rows"]) != 100 or {x["id"] for x in run["rows"]} != ids:
                raise ValueError("Incomplete or duplicate results")
            if folder and run["fingerprint"] != e3.t.study.p.signature(e3.jobs(original, task), run["settings"]):
                raise ValueError("Changed prompt fingerprint")


def metrics(labels, predictions):
    pos, neg = sum(labels), len(labels) - sum(labels)
    tp = sum(y and p is True for y, p in zip(labels, predictions, strict=True))
    tn = sum(not y and p is False for y, p in zip(labels, predictions))
    fn = sum(y and p is False for y, p in zip(labels, predictions))
    fp = sum(not y and p is True for y, p in zip(labels, predictions))
    return [pos, neg, tp, tn, fp, fn, predictions.count(None),
            round(100 * tp / pos, 2), round(100 * tn / neg, 2), round(50 * (tp / pos + tn / neg), 2)]


def paired(labels, a, b):
    counts = Counter((x == y, z == y) for y, x, z in zip(labels, a, b, strict=True))
    left, right = counts[True, False], counts[False, True]
    n = left + right
    prob = min(1., 2 * sum(comb(n, k) for k in range(min(left, right) + 1)) / 2**n)
    return [counts[True, True], left, right, counts[False, False], f"{prob:.4g}"]


def report(data, folder=None):
    validate(data, folder)
    results, comparisons, levels, costs = [], [], [], []
    for task in e3.TASKS:
        group = data[task]
        items = group["items"]
        preds = {"rule": [r["rule"] for r in items]}
        for name in MODELS:
            calls = group[name]["rows"]
            by_id = {r["id"]: decode(r["response"]) for r in calls}
            preds[name] = [by_id[r["id"]] for r in items]
            costs.append([task, name, sum(r["stop"] == "length" for r in calls),
                          *[round(sum(r[k] for r in calls), 2) for k in ("input_tokens", "output_tokens", "seconds")]])
        if task == "clariq":
            for name, answers in preds.items():
                levels.append([name, *[sum(r["label"] == k and p is True for r, p in zip(items, answers))
                                       for k in range(1, 5)]])
        variants = [("high", 3), ("extremes", 4), ("any", 2)] if task == "clariq" else [("temp", 1)]
        for label, cutoff in variants:
            idx = [i for i, x in enumerate(items) if label != "extremes" or x["label"] in (1, 4)]
            truth = [items[i]["label"] >= cutoff for i in idx]
            subset = {k: [v[i] for i in idx] for k, v in preds.items()}
            for name, answers in subset.items():
                results.append([label, name, *metrics(truth, answers)])
            comparisons.append([label, *paired(truth, subset["Qwen"], subset["Gemma"])])
    print("# E3 · external English references\n")
    print("ClariQ high (3–4) and temp are primary. Extremes uses only levels 1 and 4. Any uses levels 2–4 as positive. "
          "Invalid decisions count against recall and are listed separately.\n")
    table("Target Method Pos Neg TP TN FP FN Invalid Sensitivity-% Specificity-% Balanced-%", results)
    print("## ClariQ positive decisions by level, out of 25\n")
    table("Method L1 L2 L3 L4", levels)
    print("## Paired correctness and two-sided exact sign test\n")
    table("Target Both Qwen-only Gemma-only Neither p", comparisons)
    print("## Resource totals for 100 calls per row\n")
    table("Task Model Capped Input Output Seconds", costs)
    print("Timing includes Ollama overhead. Tokenizers differ between models.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--collect", type=Path)
    parser.add_argument("--verify", type=Path)
    parser.add_argument("--archive", type=Path, default=e3.ARCHIVE)
    args = parser.parse_args()
    data = collect(args.collect) if args.collect else json.loads(args.archive.read_text())
    report(data, args.collect or args.verify)
    if args.collect:
        with args.archive.open("x") as f:
            json.dump(data, f, indent=2)
            f.write("\n")
