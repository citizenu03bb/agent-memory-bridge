"""Rescore de-identified pairs without accessing the source store or models."""
from collections import Counter
import json
from pathlib import Path
import re
import sys

from . import e4bis as pilot
from .properties_report import table


def reference(pair, judge):
    if judge == "majority":
        return next((v for v in ("replace", "conflict", "compatible") if pair.count(v) >= 2), "unclear")
    if judge == "both":
        return pair[0] if pair[0] == pair[1] else "unclear"
    return pair[list(pilot.MODELS).index(judge)]


def validate(data):
    if set(data) != {"models", "histories"} or set(data["models"]) != set(pilot.MODELS):
        raise ValueError("Unexpected archive")
    for name, cfg in data["models"].items():
        if (set(cfg) != {"model", "digest", "ollama", "options"}
                or cfg["model"] != pilot.MODELS[name]
                or not re.fullmatch(r"[a-f0-9]{64}", cfg["digest"])
                or not re.fullmatch(r"[0-9.]+", cfg["ollama"])
                or cfg["options"] != {**pilot.OPTIONS, "num_predict": 32}):
            raise ValueError("Unexpected configuration")
    for h in data["histories"]:
        if set(h) != {"lang", "events"} or h["lang"] not in ("en", "fr"):
            raise ValueError("Unexpected history")
        for j, e in enumerate(h["events"], 1):
            if set(e) != {"labels", "visible", "pending", "same_day"} or len(e["labels"]) != j:
                raise ValueError("Missing or unexpected fields")
            if len(e["same_day"]) != j or any(type(v) is not bool for v in e["same_day"]):
                raise ValueError("Invalid date comparison")
            for pair in e["labels"]:
                if len(pair) != len(pilot.MODELS) or any(x not in pilot.LABELS + ["invalid"] for x in pair):
                    raise ValueError("Invalid annotation")
            for a, b, rel in e["pending"]:
                if max(a, b) != j or min(a, b) < 0 or a == b or rel not in ("contradicts", "supersedes"):
                    raise ValueError("Invalid proposal")
            if len(e["pending"]) > 1 or any(type(i) is not int or not 0 <= i <= j for i in e["visible"]):
                raise ValueError("Bad snapshot")


def measure(histories, judge):
    s = Counter()
    for history in histories:
        stale, uncertain, flagged = set(), set(), set()
        for j, e in enumerate(history["events"], 1):
            s["queries"] += 1
            proposals = {min(a, b): (rel if a == j or rel == "contradicts" else "reverse")
                         for a, b, rel in e["pending"]}
            for i, pair in enumerate(e["labels"]):
                label = reference(pair, judge)
                relation = proposals.get(i)
                s["reviews"] += bool(relation)
                s["supersedes"] += relation == "supersedes"
                if label in ("invalid", "unclear"):
                    uncertain.add(i)
                    s["unscored"] += bool(relation)
                    continue
                s["scored"] += 1
                s[label] += 1
                s["same_day_replace"] += label == "replace" and e["same_day"][i]
                if relation:
                    s["compatible_flags"] += label == "compatible"
                    s["exact"] += (label, relation) in (("replace", "supersedes"), ("conflict", "contradicts"))
                if label == "replace" and i not in stale:
                    s["new"] += 1
                    s["prompted"] += bool(relation)
                    s["typed"] += relation == "supersedes"
                    stale.add(i)
                    if relation:
                        flagged.add(i)
            visible = e["visible"]
            s["exposed"] += bool(stale.intersection(visible))
            if visible:
                top = visible[0]
                s["first"] += top in stale
                s["covered"] += top in flagged
                s["unknown"] += top in uncertain - stale
            else:
                s["empty"] += 1
    return s


def report(data):
    validate(data)
    histories = data["histories"]
    pairs = [p for h in histories for e in h["events"] for p in e["labels"]]
    same_day = sum(sum(e["same_day"]) for h in histories for e in h["events"])
    print("# E4 bis · non-blocking review\n")
    print(f"{len(histories)} histories, {len(pairs)} ordered pairs ({same_day} same-day). "
          f"Matching valid labels including unclear: {sum(a == b and a != 'invalid' for a, b, _ in pairs)}. "
          "Both requires agreement on a decisive label.\n")
    matrix = Counter(map(tuple, pairs))
    print("Both uses Qwen and Gemma only. Ministral and majority are exploratory additions.\n")
    table("Qwen Gemma Ministral Pairs", [[*labels, n] for labels, n in sorted(matrix.items())])
    groups = [(judge, histories, judge) for judge in ("both", *pilot.MODELS, "majority")]
    groups += [(lang, [h for h in histories if h["lang"] == lang], "both") for lang in ("en", "fr")]
    scores = [(key, measure(rows, judge)) for key, rows, judge in groups]
    for title, fields in [
        ("Pair reference", "scored replace same_day_replace conflict compatible"),
        ("Review burden and incremental replacements", "reviews supersedes unscored exact compatible_flags new prompted typed"),
        ("Unchanged brief with pending suggestions", "queries exposed first covered unknown empty"),
    ]:
        print("## " + title + "\n")
        table("Reference " + fields, [[key, *[s[k] for k in fields.split()]] for key, s in scores])
    print("See [protocol and limitations](E4BIS.md).")


if __name__ == "__main__":
    archive = Path(sys.argv[1]) if len(sys.argv) > 1 else pilot.ARCHIVE
    report(json.loads(archive.read_text()))
