"""Model-free scoring of the frozen passage-sufficiency pilot."""
import argparse
import json
from pathlib import Path
from statistics import median
import unicodedata

from . import answerability as pilot
from .run import ROOT, signature

ARCHIVE = ROOT / "answerability.json"
FIELDS = ("model", "id", "response", "seconds", "stop", "input_tokens", "output_tokens")


def normalize(text):
    return " ".join(unicodedata.normalize("NFC", text).casefold().split())


def judge(item, response):
    try:
        obj = json.loads(response)
    except ValueError:
        obj = None
    valid = (isinstance(obj, dict) and set(obj) == {"answerable", "quote"}
             and type(obj["answerable"]) is bool and isinstance(obj["quote"], str))
    yes = valid and obj["answerable"]
    quote = normalize(obj["quote"]) if valid else ""
    copied = yes and bool(quote) and quote in normalize(item["passage"])
    contains = copied and bool(item["span"]) and normalize(item["span"]) in quote
    return dict(valid=valid, raw=yes, copied=copied, contains=contains,
                no_with_quote=valid and not yes and bool(quote))


def compact(path):
    inputs = pilot.jobs()
    prompts = {i["id"]: i["prompt"] for i in inputs}
    rows = []
    for line in path.read_text().splitlines():
        row = json.loads(line)
        if not rows:
            settings = row["settings"]
            fingerprint = signature(inputs, settings)
        if (row["settings"] != settings or row["fingerprint"] != fingerprint or
                row["prompt"] != prompts[row["id"]]):
            raise ValueError("Mixed or stale inputs")
        rows.append({k: row[k] for k in FIELDS})
    if not rows:
        raise ValueError("Empty result file")
    return dict(jobs=inputs, fingerprint=fingerprint, settings=settings, rows=rows)


def evaluate(archive):
    settings = archive["settings"]
    hashes = {p.name: pilot.e2c.sha(p) for p in (pilot.DATA, pilot.rrf.DATA, pilot.rrf.ARCHIVE)}
    if (archive["fingerprint"] != signature(archive["jobs"], settings)
            or settings["inputs"] != hashes or archive["jobs"] != pilot.jobs()
            or settings["schema"] != pilot.SCHEMA):
        raise ValueError("Pilot input mismatch")
    truth = {item["id"]: item for item in pilot.cases()}
    pending = {(m, key) for m in pilot.MODELS for key in truth}
    scored = []
    for row in archive["rows"]:
        key = row["model"], row["id"]
        if key not in pending:
            raise ValueError(f"Unknown or duplicate row {key}")
        pending.remove(key)
        item = truth[row["id"]]
        scored.append({**row, **item, **judge(item, row["response"])})
    if pending:
        raise ValueError(f"Missing {len(pending)} judgments")
    return scored


def counts(rows, policy):
    positives = [r for r in rows if r["span"]]
    tp = sum(r[policy] for r in positives)
    detail = sum(r[policy] for r in rows if not r["span"] and r["kind"] != "unrelated")
    unrelated = sum(r[policy] for r in rows if r["kind"] == "unrelated")
    return [tp, len(positives) - tp, detail, unrelated]


def pairs(rows, policy):
    grouped = {}
    for r in rows:
        if r["kind"] != "unrelated":
            key = r["topic"], r["kind"]
            ok = r["valid"] and r[policy] == bool(r["span"])
            grouped[key] = grouped.get(key, True) and ok
    topics = {r["topic"] for r in rows}
    return sum(grouped.values()), sum(grouped[t, "query"] and grouped[t, "missing_detail"] for t in topics)


def passes(rows):
    tp, _, detail, unrelated = counts([r for r in rows if r["original"]], "copied")
    audited = all(r["contains"] for r in rows if r["span"] and r["copied"])
    return tp >= 11 and detail + unrelated <= 1 and pairs(rows, "copied")[0] >= 22 and audited


def table(head, data):
    print("| " + " | ".join(head.split()) + " |")
    print("|" + "---|" * len(head.split()))
    for values in data:
        print("| " + " | ".join(map(str, values)) + " |")
    print()


def report(archive, scored):
    print("# Passage answerability · pilot results\n")
    print("Raw uses the boolean. Copied additionally requires a verbatim quote. "
          "The reference span is used only for offline auditing.\n")
    original, paired, audit, languages, runs, errors = [], [], [], [], [], []
    for model in pilot.MODELS:
        rows = [r for r in scored if r["model"] == model]
        for policy in ("raw", "copied"):
            original.append([model, policy, *counts([r for r in rows if r["original"]], policy)])
            paired.append([model, policy, *counts(rows, policy), *pairs(rows, policy)])
        audit.append([model, sum(r["valid"] for r in rows), sum(r["no_with_quote"] for r in rows),
                      sum(r["raw"] and not r["copied"] for r in rows),
                      sum(r["contains"] for r in rows),
                      sum(r["copied"] and not r["contains"] for r in rows if r["span"]),
                      "PASS" if passes(rows) else "FAIL"])
        for lang in ("en", "fr"):
            subset = [r for r in rows if r["lang"] == lang]
            languages.append([model, lang, *counts(subset, "copied"), pairs(subset, "copied")[0]])
        runs.append([model, sum(r["stop"] == "length" for r in rows),
                     *[round(median(r[k] for r in rows), 3) for k in ("input_tokens", "output_tokens", "seconds")]])
        for r in sorted(rows, key=lambda x: x["id"]):
            if r["copied"] != bool(r["span"]) or not r["valid"] or (r["span"] and not r["contains"]):
                reason = ("invalid" if not r["valid"] else "false return" if not r["span"] else
                          "incomplete span" if r["copied"] else "quote rejected" if r["raw"] else "abstained")
                errors.append([model, r["id"], reason])
    print("## Original RRF tasks\n\nThe previous guarded margin returned 11 supported, 8 missing-detail and 0 unrelated passages.\n")
    table("Model Policy Hits/12 Misses/12 Detail-FP/12 Unrelated-FP/12", original)
    print("## All 60 judgments per model\n")
    table("Model Policy Hits/24 Misses/24 Detail-FP/24 Unrelated-FP/12 Pairs/24 Topics/12", paired)
    print("## Output and support checks\n")
    table("Model Valid/60 No-with-quote Rejected-yes Span-hits/24 Incomplete Gate", audit)
    print("## Languages · copied policy\n")
    table("Model Language Hits/12 Misses/12 Detail-FP/12 Unrelated-FP/6 Pairs/12", languages)
    print("## Medians per call and length stops\n")
    table("Model Capped Input-tokens Output-tokens Seconds", runs)
    print("## Copied policy errors\n")
    table("Model Case Reason", errors)
    print("~~~json\n" + json.dumps(archive["settings"], indent=2, sort_keys=True) + "\n~~~")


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
