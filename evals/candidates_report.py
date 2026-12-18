"""Replay constrained choices through the existing sentence ID verifier."""
import argparse
import json
from pathlib import Path

from . import candidates as pilot
from .properties_report import compact, table


def validated(data):
    jobs, cfg = pilot.jobs(), pilot.config()
    if (data["jobs"] != jobs or data["settings"] != cfg
            or data["fingerprint"] != pilot.m.p.signature(jobs, cfg)):
        raise ValueError("Unexpected prompt or model settings")
    calls = {r["id"]: r for r in data["rows"]}
    if len(calls) != len(data["rows"]) or set(calls) != {j["id"] for j in jobs}:
        raise ValueError("Missing or duplicate calls")
    prior = pilot.previous.validated(json.loads(pilot.links.ARCHIVE.read_text()))
    return {**prior, **calls}


def decode(lines, lang, response):
    try:
        data = json.loads(response)
    except ValueError:
        return None
    slots = pilot.candidates(lines)
    if not isinstance(data, dict) or set(data) != set(slots):
        return None
    facts = []
    for key, (end, value, unit, subjects) in slots.items():
        choice = data[key]
        if not isinstance(choice, dict) or set(choice) != {"subject", "property"}:
            return None
        name, prop = choice["subject"], choice["property"]
        if prop not in pilot.m.p.labels(lang).values():
            return None
        if name == "NONE":
            continue
        if not isinstance(name, str) or name not in subjects:
            return None
        facts.append(dict(subject_id=subjects[name], measurement_id=end, entity=name,
                          observed_property=prop, observed_unit=unit, value=value))
    return dict(facts=facts)


def adapted(cases, calls):
    result = calls.copy()
    for c in cases:
        key = pilot.links.key(c)
        r = calls[key+"-select"]
        decoded = decode(c["lines"], c["lang"], r["response"])
        result[key+"-ids"] = dict(r, response=json.dumps(decoded))
    return result


def report(data):
    calls = validated(data)
    cases = list(pilot.links.cases())
    selected = adapted(cases, calls)
    scores, choices = [], []
    shared = sum(r["input_tokens"] + r["output_tokens"] for k, r in calls.items() if k.endswith("-question"))
    totals = {"ids": 0, "select": 0}
    for mode in ("reference", "ordinal", "ambiguous"):
        for lang in pilot.m.TEXT:
            group = [c for c in cases if c["mode"] == mode and c["lang"] == lang]
            nearest = slots = none = 0
            for c in group:
                options = pilot.candidates(c["lines"])
                slots += len(options)
                nearest += sum((max(names.values()), end) in c["links"]
                               for end, _, _, names in options.values())
                parsed = json.loads(selected[pilot.links.key(c)+"-ids"]["response"])
                if parsed is not None:
                    none += len(options) - len(parsed["facts"])
            for arm, source in (("ids", calls), ("select", selected)):
                s, pairs = pilot.previous.measure(group, source, "ids")
                totals[arm] += s["tokens"]
                scores.append([mode, lang, arm, s["kept"], s["wrong_link"], s["exact"], s["verified"],
                               s["false"], len(pairs) if mode != "ambiguous" else "—", s["empty"],
                               s["invalid"], s["capped"], s["tokens"]])
                if arm == "select":
                    choices.append([mode, lang, slots, nearest, s["kept"]-s["wrong_link"], s["wrong_link"], none])
    print("# Qwen 4B · candidate selection\n")
    print("## Subject choices by measurement, independent of property\n")
    table("Mode Lang Slots Nearest-correct Select-correct Select-wrong NONE", choices)
    print("## Grounded facts and retrieval\n")
    print("Four positive/negative pairs per resolvable row. Four ambiguous controls per language. "
          "Empty means a valid response with no proposed associations. Tokens exclude shared questions.\n")
    table("Mode Lang Arm Kept Wrong-link Exact Verified False Pairs Empty Invalid Capped Tokens", scores)
    print("## Tokens including eight shared questions\n")
    table("Arm Passage Question Total", [[arm, n, shared, n+shared] for arm, n in totals.items()])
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
