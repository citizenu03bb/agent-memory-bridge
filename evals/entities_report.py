"""Offline paired diagnostics for the entity prompt."""
import argparse
from collections import Counter
import json
from math import fsum
from pathlib import Path
import re

from . import entities as pilot
from .preindex import Passage, compatible
from .preindex_report import fact_key
from .properties_report import compact, table
from .sentences_report import parse


def validated(data):
    jobs, cfg = pilot.jobs(), pilot.config()
    if (data["jobs"] != jobs or data["settings"] != cfg
            or data["fingerprint"] != pilot.m.p.signature(jobs, cfg)):
        raise ValueError("Unexpected prompt or model settings")
    calls = {r["id"]: r for r in data["rows"]}
    if len(calls) != len(data["rows"]) or set(calls) != {j["id"] for j in jobs}:
        raise ValueError("Missing or duplicate calls")
    return calls


def targets(c):
    for text in c["chunks"]:
        main = c["main"] in text
        prop = c["asked"] if main == (c["side"] == "positive") else c["other"]
        value, unit = re.search(r"(\d+) (min|px|h|Wh|W)\b", text).groups()
        yield dict(entity=c["main"] if main else c["distractor"], quote=text,
                   observed_property=pilot.m.p.labels(c["lang"])[prop], value=value, observed_unit=unit)


def measure(cases, calls, arm):
    stats = Counter()
    entities, pairs, used = set(), set(), {}
    outcomes = {}
    for c in cases:
        key = c["topic"] + "-" + c["lang"] + "-"
        doc = key + c["mode"] + "-" + c["side"]
        qid, pid = key + "question", doc + "-" + arm
        used[qid], used[pid] = calls[qid], calls[pid]
        q = parse(c["question"], c["lang"], calls[qid]["response"], "question")
        parsed = parse(c["passage"], c["lang"], calls[pid]["response"], "passage")
        valid = q is not None and parsed is not None
        stats["invalid"] += not valid
        raw, facts = parsed or ([], [])
        stats["empty"] += parsed is not None and not raw
        gold = list(targets(c))
        stats["extras"] += max(0, len(raw) - len(gold))
        for i, (actual, expected) in enumerate(zip(raw, gold)):
            if actual["entity"] == expected["entity"]:
                entities.add((doc, i))
            stats["citation"] += actual["quote"] == expected["quote"]
        stats["exact"] += len(set(map(fact_key, facts)) & set(map(fact_key, gold)))
        passage = Passage(c["passage"], c["lang"])
        matches = [f for f in facts if q and compatible(passage, q, f)]
        target = (c["main"], pilot.m.p.labels(c["lang"])[c["asked"]], c["value"], c["unit"])
        if c["side"] == "positive":
            stats["hits"] += bool(matches)
            ok = valid and bool(matches) and all(fact_key(f) == target for f in matches)
            stats["verified"] += ok
        else:
            stats["false"] += bool(matches)
            ok = valid and not matches
        outcomes[key, c["side"]] = ok
    for key, side in outcomes:
        if side == "positive" and outcomes[key, side] and outcomes[key, "negative"]:
            pairs.add(key)
    stats["capped"] = sum(r["stop"] == "length" for r in used.values())
    stats["seconds"] = round(fsum(r["seconds"] for r in used.values()), 2)
    for field in ("input_tokens", "output_tokens"):
        stats[field] = sum(r[field] for r in used.values())
    return stats, entities, pairs


def report(data):
    calls = validated(data)
    scores, changes, costs = [], [], []
    for mode in ("direct", "reference"):
        for lang in pilot.m.TEXT:
            cases = [c for c in pilot.cases() if c["lang"] == lang and c["mode"] == mode]
            base = measure(cases, calls, "base")
            copy = measure(cases, calls, "copy")
            for arm, (s, entities, pairs) in zip(("base", "copy"), (base, copy)):
                scores.append([mode, lang, arm, len(entities), s["citation"], s["exact"], s["hits"],
                               s["verified"], s["false"], len(pairs), s["invalid"], s["empty"], s["extras"]])
                costs.append([mode, lang, arm, s["input_tokens"], s["output_tokens"], s["seconds"], s["capped"]])
            changes.append([mode, lang, len(copy[1]-base[1]), len(base[1]-copy[1]),
                            len(copy[2]-base[2]), len(base[2]-copy[2])])
    print("# Qwen 4B · explicit entity copying\n")
    print("Per row, 16 fact slots, four positives, four negatives and four pairs. "
          "Invalid counts passages with a malformed extraction or unusable question.\n")
    table("Mode Lang Arm Entity Citation Grounded-exact Hits Verified False Pairs Invalid Empty Extras", scores)
    print("## Paired changes from base to copy\n")
    table("Mode Lang Entity-gains Entity-losses Pair-gains Pair-losses", changes)
    print("## Cost including four shared questions per row\n")
    table("Mode Lang Arm Input Output Seconds Capped", costs)
    print("Total tokens across both modes, counting each question once per arm.\n")
    for arm in ("base", "copy"):
        total = sum(r["input_tokens"] + r["output_tokens"] for k, r in calls.items()
                    if k.endswith(("-question", "-" + arm)))
        print(f"- {arm} {total}")
    print()
    print("Model", data["settings"]["model"], "· Digest", data["settings"]["digest"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--collect", type=Path)
    parser.add_argument("--archive", type=Path, default=pilot.ARCHIVE)
    args = parser.parse_args()
    data = compact(args.collect, pilot.jobs()) if args.collect else json.loads(args.archive.read_text())
    report(data)
    if args.collect:
        with args.archive.open("x") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
            f.write("\n")
