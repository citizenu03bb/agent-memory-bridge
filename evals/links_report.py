"""Offline evaluation of sentence links, grounding and retrieval."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re

from . import links as pilot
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
    prior = pilot.baseline.validated(json.loads(pilot.prior.ARCHIVE.read_text()))
    return {**prior, **calls}


def endpoints(lines, row):
    # Each name and each number/unit combination occurs once in these fixtures.
    name = re.compile(r"(?<!\w)" + re.escape(row["entity"]) + r"(?!\w)")
    value = re.compile(r"(?<![\w.,])" + re.escape(row["value"]) + r"\s*"
                       + re.escape(row["observed_unit"]) + r"(?![\w/])")
    subjects = [i for i, line in enumerate(lines, 1) if name.search(line)]
    measures = [i for i, line in enumerate(lines, 1) if value.search(line)]
    if len(subjects) == len(measures) == 1:
        return subjects[0], measures[0]
    return None


def extract(c, raw, arm):
    text, lang, lines = c["passage"], c["lang"], c["lines"]
    if arm == "copy":
        return parse(text, lang, raw, "passage")
    try:
        data = json.loads(raw)
    except ValueError:
        return None
    if not isinstance(data, dict) or set(data) != {"facts"} or not isinstance(data["facts"], list):
        return None
    rows = data["facts"]
    if len(rows) > 4:
        return None
    fields = pilot.schema(lang, arm, len(lines))["properties"]["facts"]["items"]["properties"]
    rebuilt = []
    for row in rows:
        if not isinstance(row, dict) or set(row) != set(fields):
            return None
        for k, spec in fields.items():
            expected = int if spec["type"] == "integer" else str
            if type(row[k]) is not expected or ("enum" in spec and row[k] not in spec["enum"]):
                return None
        start, end = row["subject_id"], row["measurement_id"]
        if start >= end or endpoints(lines, row) != (start, end):
            continue
        rebuilt.append(dict(entity=row["entity"], observed_property=row["observed_property"],
                            observed_unit=row["observed_unit"], value=row["value"],
                            quote=" ".join(lines[start-1:end])))
    parsed = parse(text, lang, json.dumps(dict(facts=rebuilt)), "passage")
    return rows, parsed[1]


def measure(cases, calls, arm):
    stats = Counter()
    results = {}
    for c in cases:
        topic, lang = c["topic"], c["lang"]
        q = calls[f"{topic}-{lang}-question"]
        question = parse(c["question"], lang, q["response"], "question")
        entry = calls[pilot.key(c)+"-"+arm]
        stats["tokens"] += entry["input_tokens"] + entry["output_tokens"]
        stats["capped"] += entry["stop"] == "length"
        parsed = extract(c, entry["response"], arm)
        valid = parsed is not None and question is not None
        stats["invalid"] += not valid
        raw, facts = parsed or ([], [])
        stats["empty"] += parsed is not None and not raw
        stats["raw"] += len(raw)
        stats["kept"] += len(facts)
        names = {c["main"], c["distractor"]}
        stats["non_name"] += sum(f["entity"] not in names for f in facts)
        if arm == "ids":
            for row in raw:
                link = row["subject_id"], row["measurement_id"]
                stats["same"] += link[0] == link[1]
                stats["gold_ids"] += link in c["links"]
                stats["name"] += row["entity"] in names
        expected = {(link, fact_key(f)) for link, f in zip(c["links"], pilot.baseline.targets(c))}
        found = set()
        matches = []
        for f in facts:
            link = endpoints(c["lines"], f)
            item = link, fact_key(f)
            stats["wrong_link"] += link not in c["links"]
            if item in expected:
                found.add(item)
            if question and compatible(Passage(c["passage"], lang), question, f):
                matches.append(item)
        stats["exact"] += len(found)
        stats["any_kept"] += bool(facts)
        if c["side"] == "positive":
            target = (c["main"], pilot.m.p.labels(lang)[c["asked"]], c["value"], c["unit"])
            ok = valid and bool(matches) and all(x in expected and x[1] == target for x in matches)
            stats["verified"] += ok
        else:
            stats["false"] += bool(matches)
            ok = valid and not matches
        results[topic, c["side"]] = ok
    paired = {t for t, side in results if side == "positive" and results[t, side] and results[t, "negative"]}
    return stats, paired


def report(data):
    calls = validated(data)
    scores, decisions, controls = [], [], []
    diagnostics = []
    totals = Counter()
    print("# Qwen 4B · sentence IDs versus copied spans\n")
    print("Each reference or ordinal row covers 16 facts in four positive/negative pairs. "
          "Ambiguous rows have four passages and no supported facts. Tokens exclude shared questions.\n")
    for mode in ("reference", "ordinal", "ambiguous"):
        for lang in pilot.m.TEXT:
            cases = [c for c in pilot.cases() if c["mode"] == mode and c["lang"] == lang]
            for arm in ("copy", "ids"):
                s, pairs = measure(cases, calls, arm)
                row = [mode, lang, arm]
                totals[arm] += s["tokens"]
                if arm == "ids":
                    diagnostics.append([mode, lang, s["raw"], s["same"], s["gold_ids"], s["name"]])
                scores.append(row + [s[k] for k in ("raw", "kept", "wrong_link", "non_name", "exact", "empty",
                                                    "invalid", "capped", "tokens")])
                if mode == "ambiguous":
                    controls.append([lang, arm, s["empty"], s["any_kept"], s["false"]])
                else:
                    decisions.append(row + [s["verified"], s["false"], len(pairs), ", ".join(sorted(pairs)) or "—"])
    table("Mode Lang Arm Raw Kept Wrong-link Non-name Exact Empty Invalid Capped Tokens", scores)
    print("## Raw ID predictions before filtering\n")
    table("Mode Lang Raw Same-ID Gold-endpoints Either-name", diagnostics)
    print("## Decisions\n")
    table("Mode Lang Arm Verified False Pairs Successful-topics", decisions)
    print("## Ambiguous passages\n")
    table("Lang Arm Strict-abstentions Any-retained False-accepts", controls)
    questions = [calls[j["id"]] for j in pilot.prior.jobs() if j["contract"].endswith("-question")]
    shared = sum(r["input_tokens"] + r["output_tokens"] for r in questions)
    print("## Tokens including eight shared questions per arm\n")
    table("Arm Passage Question Total", [[arm, n, shared, n + shared] for arm, n in totals.items()])
    print("\nModel", data["settings"]["model"], "· Digest", data["settings"]["digest"])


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
