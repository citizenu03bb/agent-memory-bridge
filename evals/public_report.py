"""Offline agreement and sensitivity analysis. Optional blind human references."""
import argparse
import csv
import json
from pathlib import Path

from . import public_questions as p
from .properties_report import table

IDS = [f"{lang}{n:02}" for lang in ("fr", "en") for n in range(1, 9)]


def validate(data):
    if set(data) != {*p.ANNOTATORS, "Qwen", "Gemma"}:
        raise ValueError("Unexpected model set")
    for name, run in data.items():
        if set(run["rows"]) != set(IDS):
            raise ValueError("Incomplete IDs")
        for r in run["rows"].values():
            x = r["answer"]
            if x is not None and (x not in p.CATEGORIES if name in p.ANNOTATORS else type(x) is not bool):
                raise ValueError("Unexpected label")


def consensus(a, b):
    return {k: a[k] if a[k] == b[k] else None for k in IDS}


def score(reference, answers, lang):
    cases = [k for k in IDS if k.startswith(lang) and reference[k] is not None]
    pos = [k for k in cases if reference[k]]
    neg = [k for k in cases if not reference[k]]
    tp = sum(answers[k] is True for k in pos)
    tn = sum(answers[k] is False for k in neg)
    bal = round(50 * (tp / len(pos) + tn / len(neg)), 2) if pos and neg else "—"
    return [len(cases), len(pos), tp, len(neg), tn, tp + tn, bal]


def report(data, human=None):
    validate(data)
    answers = {name: {k: r["answer"] for k, r in run["rows"].items()} for name, run in data.items()}
    a, b = [answers[name] for name in p.ANNOTATORS]
    refs = {label: {k: None if x is None else x != "unknown" for k, x in source.items()}
            for label, source in (("A", a), ("B", b))}
    refs = {"agreement": consensus(refs["A"], refs["B"]), **refs}
    if human is not None:
        for name in ("first", "second"):
            if set(human[name]) != set(IDS) or any(x is not None and type(x) is not bool for x in human[name].values()):
                raise ValueError("Invalid blind labels")
        refs["human"] = consensus(human["first"], human["second"])
    print("# Standalone public questions · provisional machine references\n")
    print("A is Ministral 3B and B is Gemma 3 1B. Only matching binary labels enter agreement. "
          "A dash means one class is absent.\n")
    rows, counts, costs = [], [], []
    for lang in ("fr", "en"):
        keys = [k for k in IDS if k.startswith(lang)]
        counts.append([lang, sum(a[k] is not None and a[k] == b[k] for k in keys),
                       sum(refs["agreement"][k] is not None for k in keys)])
        for label, ref in refs.items():
            for model in ("Qwen", "Gemma"):
                rows.append([lang, label, model, *score(ref, answers[model], lang)])
        for model in ("Qwen", "Gemma"):
            calls = [data[model]["rows"][k] for k in keys]
            costs.append([lang, model, sum(c["answer"] is None for c in calls),
                          *[round(sum(c[field] for c in calls), 2) for field in ("input_tokens", "output_tokens", "seconds")]])
    table("Lang Category-agreement/8 Binary-agreement/8", counts)
    table("Lang Reference Model N Specific Pass Ambiguous Reject Correct Balanced-%", rows)
    table("ID A B Agreement Qwen Gemma", [[k, a[k], b[k], refs["agreement"][k],
                                          answers["Qwen"][k], answers["Gemma"][k]] for k in IDS])
    print("## All binary calls\n")
    table("Lang Model Invalid In Out Seconds", costs)
    print("No model ranking is warranted on this sample.")


def blind_votes(path):
    with path.open(encoding="utf-8-sig") as f:
        rows = list(csv.reader(f, delimiter="\t"))[1:]
    labels = {"true": True, "false": False, "?": None}
    if len(rows) != len(IDS) or {row[0] for row in rows} != set(IDS):
        raise ValueError("Incomplete IDs")
    return {key: labels[vote.strip().lower()] for key, _, vote in rows}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--archive", type=Path, default=p.ARCHIVE)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--human", type=Path)
    group.add_argument("--sheets", nargs=2, type=Path)
    args = parser.parse_args()
    human = json.loads(args.human.read_text()) if args.human else None
    if args.sheets:
        human = dict(first=blind_votes(args.sheets[0]), second=blind_votes(args.sheets[1]))
    report(json.loads(args.archive.read_text()), human)
