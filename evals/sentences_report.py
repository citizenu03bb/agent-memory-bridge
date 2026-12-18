"""Offline field diagnostics, verified retrieval and refresh costs."""
import argparse
from collections import Counter
import json
from math import fsum
from pathlib import Path
import re

from . import sentences as pilot
from .preindex import Passage, compatible, facts
from .properties_report import compact, table

FIELDS = ("entity", "observed_property", "value", "observed_unit", "quote")


def validated(data):
    jobs = pilot.jobs()
    cfg = pilot.config()
    if (data["jobs"] != jobs or data["settings"] != cfg
            or data["fingerprint"] != pilot.m.p.signature(jobs, cfg)):
        raise ValueError("Unexpected prompt or model settings")
    calls = {r["id"]: r for r in data["rows"]}
    if len(calls) != len(data["rows"]) or set(calls) != {j["id"] for j in jobs}:
        raise ValueError("Missing or duplicate calls")
    original = pilot.previous.validated(json.loads(pilot.m.ARCHIVE.read_text()))
    return {**original, **calls}


def targets(case):
    main, other = pilot.ENTITIES.get(case["topic"], ("Atlas", "Boreal"))
    for text in pilot.split(case["passage"]):
        entity = main if main in text else other
        prop = case["asked"] if (entity == main) == (case["side"] == "positive") else case["other"]
        value, unit = re.search(r"(\d+) (min|px|h|Wh|W)\b", text).groups()
        yield dict(entity=entity, observed_property=pilot.m.p.labels(case["lang"])[prop],
                   value=value, observed_unit=unit, quote=text)


def parse(text, lang, raw, part):
    try:
        fields = json.loads(raw)
        schema = pilot.m.schema(lang, part)["properties"]
        if not isinstance(fields, dict) or set(fields) != set(schema):
            raise ValueError
        if part == "passage":
            rows = fields["facts"]
            schema = schema["facts"]["items"]["properties"]
            if not isinstance(rows, list) or len(rows) > 4:
                raise ValueError
        else:
            rows = [fields]
        for row in rows:
            if not isinstance(row, dict) or set(row) != set(schema):
                raise ValueError
            for key, spec in schema.items():
                if not isinstance(row[key], str) or ("enum" in spec and row[key] not in spec["enum"]):
                    raise ValueError
        if part == "question":
            return fields if fields["entity"] and fields["entity"] in text else None
        return rows, facts(Passage(text, lang), raw, True)
    except ValueError:
        return None


def measure(cases, calls, split):
    stats = Counter()
    used, refresh = [], []
    results = {}
    questions = {}
    for c in cases:
        key = c["topic"] + "-" + c["lang"] + "-"
        if key not in questions:
            q = calls[key + "shared-question"]
            used.append(q)
            questions[key] = parse(c["question"], c["lang"], q["response"], "question")
        question = questions[key]
        gold = list(targets(c))
        passage = Passage(c["passage"], c["lang"])
        chunks = pilot.split(passage.text) if split else [passage.text]
        stored = []
        valid = question is not None
        for i, text in enumerate(chunks):
            entry = calls[key + c["side"] + "-" + (str(i) if split else "passage")]
            used.append(entry)
            if i == 0:
                refresh.append(entry)
            parsed = parse(text, c["lang"], entry["response"], "passage")
            if parsed is None:
                valid = False
                continue
            raw, grounded = parsed
            stored.extend(grounded)
            slots = [gold[i]] if split else gold
            stats["extra"] += max(0, len(raw) - len(slots))
            for actual, expected in zip(raw, slots):
                for field in FIELDS:
                    stats[field] += actual[field] == expected[field]
        stats["invalid"] += not valid
        stats["stored"] += len(stored)
        expected = {pilot.previous.fact_key(f) for f in gold}
        stats["exact"] += len({pilot.previous.fact_key(f) for f in stored} & expected)
        matches = [f for f in stored if question and compatible(passage, question, f)]
        target = (pilot.ENTITIES.get(c["topic"], ("Atlas", "Boreal"))[0],
                  pilot.m.p.labels(c["lang"])[c["asked"]], c["value"], c["unit"])
        if c["side"] == "positive":
            ok = valid and bool(matches) and all(pilot.previous.fact_key(f) == target for f in matches)
            stats["hits"] += bool(matches)
            stats["verified"] += ok
        else:
            stats["false"] += bool(matches)
            ok = valid and not matches
        results[key, c["side"]] = ok
    stats["pairs"] = sum(results[k, "positive"] and results[k, "negative"] for k in questions)
    stats["questions"] = len(questions)
    stats["calls"] = len(used)
    stats["capped"] = sum(r["stop"] == "length" for r in used)
    stats["seconds"] = round(fsum(r["seconds"] for r in used), 2)
    for k in ("input_tokens", "output_tokens"):
        stats[k] = sum(r[k] for r in used)
    stats["refresh"] = sum(r["input_tokens"] + r["output_tokens"] for r in refresh)
    return stats


def report(data):
    calls = validated(data)
    scores, fields, costs = [], [], []
    for group in ("original", "new"):
        for lang in ("en", "fr"):
            cases = [c for c in pilot.cases() if c["lang"] == lang
                     and (c["topic"] in pilot.ENTITIES) == (group == "new")]
            for arm in ("passage", "sentence"):
                s = measure(cases, calls, arm == "sentence")
                head = [group, lang, arm]
                scores.append([*head, *[s[k] for k in ("questions", "hits", "verified", "false", "pairs", "invalid")]])
                fields.append([*head, 2 * len(cases), *[s[k] for k in (*FIELDS, "extra", "stored", "exact")]])
                costs.append([*head, *[s[k] for k in ("calls", "capped", "input_tokens", "output_tokens", "seconds", "refresh")]])
    print("# Qwen 4B · whole passage versus sentence extraction\n")
    print("## Decisions on the original passage after merging facts\n")
    table("Set Lang Arm Questions Hits Verified False Complete-pairs Invalid-passages", scores)
    print("## Exact raw fields in source order and order-independent grounded tuples\n")
    table("Set Lang Arm Slots Entity Property Value Unit Citation Extras Stored Exact-tuples", fields)
    print("## Cost per arm, including shared question extraction\n")
    print("Refresh is projected total tokens to replace the first sentence in each passage once. "
          "Questions are shared across arms. Whole-passage timings on original cases come from the earlier run.\n")
    table("Set Lang Arm Calls Capped Input Output Seconds Refresh", costs)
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
