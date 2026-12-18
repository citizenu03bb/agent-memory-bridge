"""Offline gate scoring and conditional replay of both prior extractors."""
import argparse
import json
from math import fsum
from pathlib import Path

from . import properties_report as ref
from . import temporal_binary as pilot

ARCHIVE = pilot.rule.p.ROOT / "temporal_binary.json"


def decode(raw):
    try:
        fields = json.loads(raw)
    except ValueError:
        return None
    if isinstance(fields, dict) and set(fields) == {"identifiable"} and type(fields["identifiable"]) is bool:
        return fields["identifiable"]
    return None


def evaluate(data):
    previous = json.loads(pilot.prior.ARCHIVE.read_text())
    pairs = pilot.prior.evaluate(previous)
    jobs = pilot.jobs()
    cfg = pilot.config(previous["settings"])
    if (data["jobs"] != jobs or data["settings"] != cfg
            or data["fingerprint"] != pilot.rule.p.signature(jobs, cfg)):
        raise ValueError("Unexpected inputs or settings")
    calls = {r["id"]: r for r in data["rows"]}
    if len(calls) != len(data["rows"]) or set(calls) != {j["id"] for j in jobs}:
        raise ValueError("Missing, duplicate or unexpected calls")
    rows = []
    for gloss, rule in pairs:
        key = rule["id"].removesuffix("-rule")
        if gloss["id"] != key + "-gloss":
            raise ValueError("Unpaired control")
        call = calls[key]
        rows.append(dict(id=key, lang=rule["lang"], cohort=rule["cohort"], topic=rule.get("topic"),
                         specific=rule["prop"] != "unknown", decision=decode(call["response"]),
                         gate=call, gloss=gloss, rule=rule))
    return rows


def confusion(rows):
    return [sum(r["specific"] == target and r["decision"] is decision for r in rows)
            for target in (True, False) for decision in (True, False, None)]


def replay(rows, arm):
    specific = [r for r in rows if r["specific"]]
    ambiguous = [r for r in rows if not r["specific"]]
    exact = [r for r in specific if r[arm]["exact"]]
    guesses = [r for r in ambiguous if r[arm]["valid"] and r[arm]["pred"] != "unknown"]
    wrong = [r for r in specific if r[arm]["valid"] and not r[arm]["exact"]
             and r[arm]["pred"] != "unknown"]
    return [len(exact), sum(r["decision"] is True for r in exact),
            sum(r["decision"] is not True for r in exact),
            sum(r["decision"] is False for r in wrong),
            sum(r[arm]["pred"] == "unknown" for r in ambiguous),
            len(guesses), sum(r["decision"] is True for r in guesses)]


def metrics(rows):
    tp, _, bad_pos, _, tn, bad_neg = confusion(rows)
    n = sum(r["specific"] for r in rows)
    balanced = 50 * (tp / n + tn / (len(rows) - n))
    matched = {(r["topic"], r["specific"]): r["decision"] for r in rows if r["cohort"] == "fresh"}
    pairs = sum(matched[k, True] is True and matched[k, False] is False for k, side in matched if side)
    enough = all(confusion([r for r in rows if r["cohort"] == c])[4] >= 3 for c in ("prior", "fresh"))
    passed = enough and tp >= 46 and pairs >= 3 and replay(rows, "rule")[2] == 0
    return [tp, tn, bad_pos + bad_neg, round(balanced, 2), pairs, "PASS" if passed else "FAIL"]


def costs(rows, arm):
    baseline = [r[arm] for r in rows]
    gates = [r["gate"] for r in rows]
    kept = [r[arm] for r in rows if r["decision"] is True]
    result = [len(gates), len(kept)]
    for key in ("input_tokens", "output_tokens", "seconds"):
        aggregate = fsum if key == "seconds" else sum
        direct = aggregate(r[key] for r in baseline)
        overhead = aggregate(r[key] for r in gates)
        total = overhead + aggregate(r[key] for r in kept)
        result.extend(round(x, 2) for x in (direct, overhead, total, total - direct))
    return result


def report(data):
    rows = evaluate(data)
    scores, details, decisions, resources, errors = [], [], [], [], []
    for lang in ("en", "fr"):
        group = [r for r in rows if r["lang"] == lang]
        scores.append([lang, *metrics(group)])
        for cohort in ("prior", "fresh"):
            details.append([lang, cohort, *confusion([r for r in group if r["cohort"] == cohort])])
        for arm in ("rule", "gloss"):
            decisions.append([lang, arm, *replay(group, arm)])
            resources.append([lang, arm, *costs(group, arm)])
        for r in group:
            if r["decision"] != r["specific"]:
                errors.append([r["id"], r["rule"]["prop"], r["decision"], r["rule"]["pred"]])
    print("# Independent temporal decision · Qwen 4B\n")
    print("## Binary decision\n")
    ref.table("Lang Pass/48 Reject/8 Invalid Balanced-% Matched/4 Gate", scores)
    print("Prior and fresh refer to the two cohorts from the preceding study. All questions are reused.\n")
    ref.table("Lang Set Specific-pass Specific-reject Specific-invalid Ambig-pass Ambig-reject Ambig-invalid", details)
    print("## Conditional extraction\n")
    print("Exact, lost and prevented counts concern specific questions. Unknown and guess counts concern ambiguous questions. "
          "Direct unknowns count even if the unit was wrong.\n")
    ref.table("Lang Arm Direct-exact Gated-exact Lost Wrong-prevented Direct-unknown Direct-guesses Gated-guesses", decisions)
    print("## Estimated sequential costs\n")
    print("Direct is extraction alone. Gate is the gross decision cost, shared across both simulations. "
          "Total includes only passed extractions. Delta is total minus direct.\n")
    ref.table("Lang Arm Gates Kept In-direct In-gate In-total In-delta Out-direct Out-gate Out-total Out-delta "
              "Sec-direct Sec-gate Sec-total Sec-delta", resources)
    print("## Binary errors\n")
    ref.table("ID Target Decision Archived-rule-property", errors)
    cfg = data["settings"]
    print("Capped gate calls", sum(r["gate"]["stop"] == "length" for r in rows))
    print("\nModel", cfg["model"], "· Ollama", cfg["ollama"], "· Digest", cfg["digest"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--from-run", type=Path)
    parser.add_argument("--archive", type=Path, default=ARCHIVE)
    args = parser.parse_args()
    data = ref.compact(args.from_run, pilot.jobs()) if args.from_run else json.loads(args.archive.read_text())
    report(data)
    if args.from_run:
        with args.archive.open("x") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
            f.write("\n")
