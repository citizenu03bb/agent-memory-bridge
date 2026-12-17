"""Score temporal questions once each, offline, including archived controls."""
import argparse
from collections import Counter
import json
from pathlib import Path

from . import independent_report as previous
from . import properties_report as ref
from . import temporal as t

ARCHIVE = t.p.ROOT / "temporal.json"


def score(case, row):
    lang = case["lang"]
    fields = previous.parse(row["response"], t.split.FIELDS["question"])
    rules = t.split.schema(lang, "question")["properties"]
    valid = fields is not None and all(fields[k] in rule["enum"] for k, rule in rules.items())
    labels = {v: k for k, v in t.p.labels(lang).items()}
    prop = labels[fields["requested_property"]] if valid else "invalid"
    unit = fields["requested_unit"] if valid else "invalid"
    return {**case, **row, "pred": prop, "valid": valid, "unit_ok": unit == case["unit"],
            "exact": prop == case["prop"] and unit == case["unit"]}


def evaluate(data):
    prior = json.loads(t.PRIOR.read_text())
    calls = previous.validate(prior)
    cfg = {**prior["settings"], "independent": t.p.e2c.sha(t.PRIOR)}
    if (data["jobs"] != t.jobs() or data["settings"] != cfg
            or data["fingerprint"] != t.p.signature(data["jobs"], cfg)):
        raise ValueError("Unexpected prompts or settings")
    rows = {r["id"]: r for r in data["rows"]}
    if len(rows) != len(data["rows"]) or set(rows) != {c["id"] for c in t.cases()}:
        raise ValueError("Missing, duplicate or unexpected IDs")
    fresh = [score(c, rows[c["id"]]) for c in t.cases()]
    old = []
    for c in t.split.cases():
        if c["side"] == "positive" and c["requested_unit"] in ("s", "min", "h"):
            key = c["topic"] + "-" + c["lang"] + "-shared-question"
            old.append(score(dict(lang=c["lang"], prop=c["requested_property"],
                                  unit=c["requested_unit"]), calls[key]))
    return fresh, old


def summary(rows):
    triples = [[r for r in rows if r["process"] == proc and r["prop"] == prop]
               for proc in t.PROCESSES for prop in t.TEMPLATES]
    correct = sum(all(r["exact"] for r in group) for group in triples)
    wrong = sum(all(r["valid"] and r["prop"] != r["pred"] for r in group)
                and len({r["pred"] for r in group}) == 1 for group in triples)
    hits = Counter(r["prop"] for r in rows if r["exact"])
    passed = sum(hits.values()) >= 33 and min(hits[k] for k in t.TEMPLATES) >= 8 and correct >= 10
    return [correct, wrong, "PASS" if passed else "FAIL"]


def report(data):
    fresh, old = evaluate(data)
    scores, triples, errors, costs = [], [], [], []
    for lang in ("en", "fr"):
        new = [r for r in fresh if r["lang"] == lang]
        groups = [("prior", [r for r in old if r["lang"] == lang]), ("new", new)]
        groups += [(k, [r for r in new if k in (r["style"], r["prop"])])
                   for k in (*t.STYLES, *t.TEMPLATES)]
        for label, rows in groups:
            scores.append([lang, label, len(rows), sum(r["valid"] for r in rows),
                           sum(r["prop"] == r["pred"] for r in rows),
                           sum(r["unit_ok"] for r in rows), sum(r["exact"] for r in rows)])
        triples.append([lang, *summary(new)])
        errors.extend([lang, *key, n] for key, n in sorted(Counter(
            (r["style"], r["prop"], r["pred"]) for r in new if r["pred"] != r["prop"]).items()))
        costs.append([lang, len(new), sum(r["stop"] == "length" for r in new),
                      *[round(sum(r[k] for r in new), 2) for k in ("input_tokens", "output_tokens", "seconds")]])
    pairs = list(zip(fresh[::2], fresh[1::2], strict=True))
    print("# Temporal questions · Qwen 4B\n")
    print("Prior questions are separate. New questions are broken down by wording and by property.\n")
    ref.table("Language Group N Valid Property Unit Both", scores)
    print("## Matched triples per language (12 each)\n")
    ref.table("Language All-correct Same-wrong-property Gate", triples)
    same = sum(a["valid"] and b["valid"] and a["pred"] == b["pred"] for a, b in pairs)
    both = sum(a["exact"] and b["exact"] for a, b in pairs)
    print(f"Of {len(pairs)} bilingual pairs, {same} agree on property and {both} are fully correct in both languages.\n")
    print("## Property errors on new questions\n")
    ref.table("Language Wording Expected Predicted Count", errors)
    print("## New inference totals\n")
    ref.table("Language Calls Capped Input-tokens Output-tokens Seconds", costs)
    cfg = data["settings"]
    print("Model", cfg["model"], "· Ollama", cfg["ollama"], "· Digest", cfg["digest"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--from-run", type=Path)
    parser.add_argument("--archive", type=Path, default=ARCHIVE)
    args = parser.parse_args()
    data = ref.compact(args.from_run, t.jobs()) if args.from_run else json.loads(args.archive.read_text())
    report(data)
    if args.from_run:
        with args.archive.open("x") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
            f.write("\n")
