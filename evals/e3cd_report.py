"""Rescore AmbigNQ consensus and unlabeled WildChat behavior separately."""
import argparse
from collections import Counter
import json
from pathlib import Path

from . import e3cd as pilot
from . import e3_report as stats

MODELS = stats.MODELS
METHODS = ("rule", *MODELS)


def collect(folder):
    data = {}
    configs = pilot.e3.t.configs()
    for task in ("ambig", "wild"):
        rows = pilot.sample(folder, task)
        inputs = pilot.jobs(rows, task)
        group = data[task] = {"items": [{k: v for k, v in r.items() if k != "text"} for r in rows]}
        for name in MODELS:
            run = stats.compact(folder / f"{task}-{name}.jsonl", inputs)
            if run["settings"] != pilot.config(configs[name], task):
                raise ValueError("Unexpected configuration")
            answers = {x["id"]: stats.decode(x["response"]) for x in run["rows"]}
            if len(run["rows"]) != len(rows):
                raise ValueError("Incomplete run")
            usage = {}
            for lang in (("en",) if task == "ambig" else ("fr", "en")):
                calls = [x for x in run["rows"] if task == "ambig" or x["id"].startswith(lang)]
                usage[lang] = [len(calls), sum(x["stop"] == "length" for x in calls),
                               *[round(sum(x[k] for x in calls), 2)
                                 for k in ("input_tokens", "output_tokens", "seconds")]]
            group[name] = dict(settings=run["settings"], answers=answers, usage=usage)
            if task == "ambig":
                group[name]["fingerprint"] = run["fingerprint"]
    return data


def validate(data, folder=None):
    configs = pilot.e3.t.configs()
    for task in ("ambig", "wild"):
        group = data[task]
        rows = group["items"]
        ids = {x["id"] for x in rows}
        if len(ids) != 100 or len(rows) != 100 or any(type(x["rule"]) is not bool for x in rows):
            raise ValueError("Unexpected sample")
        if task == "wild":
            if ids != {f"{lang}{n:02}" for lang in ("fr", "en") for n in range(50)}:
                raise ValueError("Unexpected anonymous IDs")
        elif Counter(r["label"] for r in rows) != {0: 50, 1: 50}:
            raise ValueError("Unbalanced sample")
        if folder:
            original = pilot.sample(folder, task)
            if rows != [{k: v for k, v in r.items() if k != "text"} for r in original]:
                raise ValueError("Changed source manifest")
        for model in MODELS:
            run = group[model]
            if run["settings"] != pilot.config(configs[model], task):
                raise ValueError("Unexpected settings")
            if set(run["answers"]) != ids or any(x is not None and type(x) is not bool
                                                   for x in run["answers"].values()):
                raise ValueError("Invalid answer archive")
            if folder and task == "ambig" and run["fingerprint"] != pilot.e3.t.study.p.signature(
                    pilot.jobs(original, task), run["settings"]):
                raise ValueError("Changed input fingerprint")


def predictions(group, prefix=""):
    items = [r for r in group["items"] if r["id"].startswith(prefix)]
    return {"rule": [r["rule"] for r in items],
            **{name: [group[name]["answers"][r["id"]] for r in items] for name in MODELS}}


def agreement(a, b):
    pairs = Counter(zip(a, b, strict=True))
    counts = [pairs[k] for k in ((True, True), (True, False), (False, True), (False, False))]
    return [*counts, len(a) - sum(counts)]


def report(data, folder=None):
    validate(data, folder)
    table = stats.table
    truth = [r["label"] == 1 for r in data["ambig"]["items"]]
    preds = predictions(data["ambig"])
    print("# E3c · AmbigNQ development consensus\n")
    print("Positive means multiple interpretations. Invalid outputs count against recall.\n")
    table("Method Pos Neg TP TN FP FN Invalid Sensitivity-% Specificity-% Balanced-%",
          [[name, *stats.metrics(truth, values)] for name, values in preds.items()])
    table("Both-correct Qwen-only Gemma-only Neither Exact-p",
          [stats.paired(truth, preds["Qwen"], preds["Gemma"])])
    print("## E3d · WildChat requests without reference labels\n")
    print("Positive means strong clarification need. These are decision rates, not accuracy.\n")
    rates, paired = [], []
    for lang in ("en", "fr"):
        preds = predictions(data["wild"], lang)
        for name, values in preds.items():
            rates.append([lang, name, len(values), values.count(True), values.count(False),
                          values.count(None), round(100 * values.count(True) / len(values), 2)])
        paired.append([lang, *agreement(preds["Qwen"], preds["Gemma"])])
    table("Lang Method N Positive Negative Invalid Positive-%", rates)
    table("Lang Both-positive Qwen-only-positive Gemma-only-positive Both-negative Invalid-pairs", paired)
    print("## Resources\n")
    table("Task Model Lang N Capped Input Output Seconds",
          [[task, name, lang, *values] for task in ("ambig", "wild") for name in MODELS
           for lang, values in data[task][name]["usage"].items()])
    print("Separate blocks include server overhead. Model tokenizers differ.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--collect", type=Path)
    parser.add_argument("--verify", type=Path)
    parser.add_argument("--archive", type=Path, default=pilot.ARCHIVE)
    args = parser.parse_args()
    data = collect(args.collect) if args.collect else json.loads(args.archive.read_text())
    report(data, args.collect or args.verify)
    if args.collect:
        with args.archive.open("x") as f:
            json.dump(data, f, indent=2)
            f.write("\n")
