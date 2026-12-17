"""Reproducible, model-free verification and paired scoring for properties.py."""
import argparse
import json
from pathlib import Path
import re
from statistics import median
import unicodedata

from . import properties as pilot
from .run import ROOT, signature

ARCHIVE = ROOT / "properties.json"
POLICIES = ("base", "property", "unit", "structured")
CATEGORICAL = {"credential", "browser"}


def norm(text):
    return " ".join(unicodedata.normalize("NFC", text).split())


def value_unit(text, unit):
    """Match the reported symbol on a literal value. In particular MB != MB/s."""
    if unit == "none":
        return bool(text)
    if unit not in pilot.UNITS:
        return False
    return bool(re.search(r"(?<![\w.,])\d+(?:[.,]\d+)?\s*" + re.escape(unit) + r"(?![\w/])", text))


def decode(lang, arm, raw):
    try:
        fields = json.loads(raw)
    except ValueError:
        return None
    props = pilot.schema(lang, arm)["properties"]
    if not isinstance(fields, dict) or set(fields) != set(props):
        return None
    for name, rule in props.items():
        expected = bool if rule["type"] == "boolean" else str
        if type(fields[name]) is not expected or ("enum" in rule and fields[name] not in rule["enum"]):
            return None
    if arm == "structured":
        reverse = {label: key for key, label in pilot.labels(lang).items()}
        for name in ("requested_property", "observed_property"):
            fields[name] = reverse[fields[name]]
    return fields


def verify(lang, passage, arm, raw):
    """Use only the candidate passage and model output. No labels or expected spans."""
    fields = decode(lang, arm, raw)
    if fields is None:
        return dict(valid=False, copied=False, accepted=False, prop=False, unit=False, fields={})
    quote = norm(fields["quote"])
    copied = bool(quote) and quote in norm(passage)
    prop = unit = False
    if arm == "base":
        accepted = copied and fields["answerable"]
    else:
        ask, got = fields["requested_property"], fields["observed_property"]
        need, have = fields["requested_unit"], fields["observed_unit"]
        prop = ask == got and ask != "unknown"
        unit = (need in pilot.UNITS and have in pilot.UNITS and
                pilot.UNITS[need] == pilot.UNITS[have] and value_unit(quote, have))
        categorical = (ask in CATEGORICAL) == (need == "none")
        accepted = copied and prop and unit and categorical
    return dict(valid=True, copied=copied, accepted=accepted, prop=prop and copied,
                unit=unit and copied, fields=fields)


def compact(path, jobs=None):
    if jobs is None:
        jobs = pilot.jobs()
    by_id = {j["id"]: j for j in jobs}
    rows = []
    for line in path.read_text().splitlines():
        row = json.loads(line)
        if not rows:
            settings = row["settings"]
            fingerprint = signature(jobs, settings)
        if (row["settings"] != settings or row["fingerprint"] != fingerprint or
                any(row[k] != v for k, v in by_id[row["id"]].items())):
            raise ValueError("Mixed or stale input")
        rows.append({k: row[k] for k in ("id", "response", "stop", "input_tokens", "output_tokens", "seconds")})
    if not rows:
        raise ValueError("No calls")
    return dict(jobs=jobs, settings=settings, fingerprint=fingerprint, rows=rows)


def evaluate(archive):
    cfg = archive["settings"]
    schemas = {lang + "-" + arm: pilot.schema(lang, arm)
               for lang in ("en", "fr") for arm in ("base", "structured")}
    if (cfg["schemas"] != schemas or cfg["data"] != pilot.e2c.sha(pilot.DATA) or archive["jobs"] != pilot.jobs()
            or signature(archive["jobs"], cfg) != archive["fingerprint"]):
        raise ValueError("Inputs changed")
    pending = {j["id"] for j in archive["jobs"]}
    truth = {(c["topic"], c["lang"], c["side"]): c for c in pilot.cases()}
    scored = []
    for row in archive["rows"]:
        if row["id"] not in pending:
            raise ValueError("Duplicate or unknown ID")
        pending.remove(row["id"])
        topic, lang, side, arm = row["id"].split("-")
        case = truth[topic, lang, side]
        result = verify(lang, case["passage"], arm, row["response"])
        quote = norm(result["fields"].get("quote", ""))
        complete = result["copied"] and norm(case["span"]) in quote
        scored.append({**row, **case, **result, "arm": arm, "complete": complete})
    if pending:
        raise ValueError(f"{len(pending)} missing calls")
    return scored


def decisions(rows, lang, policy):
    arm = "base" if policy == "base" else "structured"
    field = {"property": "prop", "unit": "unit"}.get(policy, "accepted")
    return {(r["topic"], r["side"]): dict(r, show=r[field])
            for r in rows if r["lang"] == lang and r["arm"] == arm}


def metrics(rows, lang, policy):
    chosen = decisions(rows, lang, policy)
    pos = [r for r in chosen.values() if r["side"] == "positive"]
    neg = [r for r in chosen.values() if r["side"] == "negative"]
    hits = sum(r["show"] for r in pos)
    verified = sum(r["show"] and r["complete"] for r in pos)
    false = sum(r["show"] for r in neg)
    pairs = sum(r["show"] and chosen[r["topic"], "negative"]["valid"]
                and not chosen[r["topic"], "negative"]["show"] for r in pos)
    passed = hits >= 11 and verified == hits and false <= 1 and pairs >= 11
    return dict(hits=hits, verified=verified, false=false, pairs=pairs, passed=passed)


def table(header, rows):
    print("| " + " | ".join(header.split()) + " |")
    print("|" + "---|" * len(header.split()))
    for row in rows:
        print("| " + " | ".join(map(str, row)) + " |")
    print()


def report(archive, rows):
    print("# Property and unit verification · Qwen 4B\n")
    print("## Decisions and paired success\n")
    print("All counts out of 12 per language. Property and unit are separate checks on the same structured output.\n")
    decisions_table, extraction, changes, errors, traps, runtime = [], [], [], [], [], []
    for lang in ("en", "fr"):
        for policy in POLICIES:
            m = metrics(rows, lang, policy)
            decisions_table.append([lang, policy, m["hits"], m["verified"], m["false"], m["pairs"],
                                    ("PASS" if m["passed"] else "FAIL") if policy in ("base", "structured") else "—"])
            group = [r for r in decisions(rows, lang, policy).values() if r["side"] == "negative"]
            traps.append([lang, policy, *[sum(r["show"] for r in group if r["kind"] == kind)
                                         for kind in ("property", "unit", "both")]])
        original = decisions(rows, lang, "base")
        structured = decisions(rows, lang, "structured")
        for side in ("positive", "negative"):
            gain = loss = 0
            for key, a in original.items():
                if key[1] != side:
                    continue
                b = structured[key]
                target = side == "positive"
                ok_a = a["valid"] and a["show"] == target
                ok_b = b["valid"] and b["show"] == target
                gain += int(ok_b and not ok_a)
                loss += int(ok_a and not ok_b)
            changes.append([lang, side, gain, loss])
        part = list(structured.values())
        exact = [sum(r["fields"].get(k) == r[k] for r in part) for k in pilot.KEYS]
        all_fields = sum(all(r["fields"].get(k) == r[k] for k in pilot.KEYS) for r in part)
        extraction.append([lang, *exact, all_fields, sum(r["complete"] for r in part)])
        for arm, chosen in (("base", original), ("structured", structured)):
            subset = list(chosen.values())
            runtime.append([lang, arm, sum(r["valid"] for r in subset),
                            sum(r["stop"] == "length" for r in subset),
                            *[round(median(r[k] for r in subset), 3) for k in ("input_tokens", "output_tokens", "seconds")]])
            for key, r in sorted(chosen.items()):
                if not r["valid"]:
                    reason = "invalid"
                elif key[1] == "negative" and r["show"]:
                    reason = "false return"
                elif key[1] == "positive" and not r["show"]:
                    reason = "rejected"
                elif r["show"] and not r["complete"]:
                    reason = "incomplete span"
                else:
                    continue
                errors.append([r["id"], r["kind"], reason])
    table("Language Policy Hits Verified False-returns Pairs Gate", decisions_table)
    print("## False returns by trap · each out of four\n")
    table("Language Policy Property Unit Both", traps)
    print("## Structured extraction · each out of 24\n")
    table("Language Requested-property Requested-unit Observed-property Observed-unit All-four Span", extraction)
    print("## Paired decision changes from baseline\n")
    table("Language Type Gains Losses", changes)
    print("## Median tokens and time per call\n")
    table("Language Arm Valid/24 Capped Input Output Seconds", runtime)
    print("## Errors in the two primary arms\n")
    table("Case Trap Result", errors)
    print("Model:", archive["settings"]["model"], "· Digest:", archive["settings"]["digest"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--from-run", type=Path)
    parser.add_argument("--archive", type=Path, default=ARCHIVE)
    args = parser.parse_args()
    archive = compact(args.from_run) if args.from_run else json.loads(args.archive.read_text())
    rows = evaluate(archive)
    if args.from_run:
        with args.archive.open("x") as f:
            json.dump(archive, f, ensure_ascii=False, indent=2)
            f.write("\n")
    report(archive, rows)
