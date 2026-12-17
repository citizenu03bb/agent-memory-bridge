"""Offline cross-over, paired decisions and observed inference costs."""
import argparse
import json
from pathlib import Path

from . import independent as exp
from . import properties as p
from . import properties_report as ref

ARCHIVE = p.ROOT / "independent.json"
ARMS = ("base", "joint", "passage-only", "question-only", "split")
NEW = {c["topic"] for c in p.cases(exp.DATA)}


def validate(archive):
    prior = json.loads(exp.PRIOR.read_text())
    ref.evaluate(prior)
    cfg = archive["settings"]
    expected = exp.config(prior["settings"])
    if (cfg != expected or archive["jobs"] != exp.jobs()
            or p.signature(archive["jobs"], cfg) != archive["fingerprint"]):
        raise ValueError("Inputs or settings differ from the frozen design")
    calls = {r["id"]: r for r in archive["rows"]}
    if len(calls) != len(archive["rows"]) or set(calls) != {j["id"] for j in archive["jobs"]}:
        raise ValueError("Missing, duplicate or unexpected calls")
    return {**calls, **{r["id"]: r for r in prior["rows"]}}


def parse(raw, keys):
    try:
        fields = json.loads(raw)
    except ValueError:
        return None
    if not isinstance(fields, dict) or set(fields) != set(keys):
        return None
    return fields


def combine(q, doc):
    if q is None or doc is None:
        return "null"
    return json.dumps({**{k: q[k] for k in exp.FIELDS["question"]},
                       **{k: doc[k] for k in exp.FIELDS["passage"]}})


def evaluate(calls):
    rows = []
    for c in exp.cases():
        lang = c["lang"]
        prefix = c["topic"] + "-" + lang + "-"
        key = prefix + c["side"] + "-"
        joint = calls[key + "structured"]["response"]
        old = parse(joint, (*p.KEYS, "quote")) if ref.decode(lang, "structured", joint) else None
        q = parse(calls[prefix + "shared-question"]["response"], exp.FIELDS["question"])
        doc = parse(calls[key + "passage"]["response"], exp.FIELDS["passage"])
        arms = {"base": calls[key + "base"]["response"], "joint": joint,
                "passage-only": combine(old, doc), "question-only": combine(q, old),
                "split": combine(q, doc)}
        for arm, raw in arms.items():
            r = ref.verify(lang, c["passage"], "base" if arm == "base" else "structured", raw)
            fields = r["fields"]
            complete = r["copied"] and ref.norm(c["span"]) in ref.norm(fields["quote"])
            rows.append({**c, **r, "policy": arm, "complete": complete,
                         "arm": "base" if arm == "base" else "structured"})
    return rows


def cost(calls, topics, lang, arm):
    """Charge both alternatives. Cold counts the shared question twice."""
    parts = {"base": ("base",), "joint": ("structured",), "split": ("question", "passage")}
    group = []
    for key, row in calls.items():
        topic, language, _, part = key.split("-")
        if topic in topics and language == lang and part in parts[arm]:
            group.append(row)
    questions = [r for r in group if r["id"].endswith("-question")]
    n = 2 * len(topics)
    result = [len(group), sum(r["stop"] == "length" for r in group)]
    for k in ("input_tokens", "output_tokens", "seconds"):
        total = sum(r[k] for r in group)
        cold = total + sum(r[k] for r in questions)
        result.extend([round(total, 2), round(total / n, 2), round(cold / n, 2)])
    return result


def report(archive):
    calls = validate(archive)
    rows = evaluate(calls)
    scores, extraction, costs, changes = [], [], [], []
    for name, topics in (("original", {r["topic"] for r in rows} - NEW), ("new", NEW)):
        for lang in ("en", "fr"):
            selected = [r for r in rows if r["topic"] in topics and r["lang"] == lang]
            for arm in ARMS:
                group = [r for r in selected if r["policy"] == arm]
                m = ref.metrics(group, lang, "base" if arm == "base" else "structured")
                n = len(topics)
                passed = m["passed"] if name == "original" else m["pairs"] == m["verified"] == n
                gate = ("PASS" if passed else "FAIL") if arm == "split" else "—"
                scores.append([name, lang, arm, n, m["hits"], m["verified"], m["false"], m["pairs"],
                               sum(not r["valid"] for r in group), gate])
                if arm in ("joint", "split"):
                    exact = [sum(r["fields"].get(k) == r[k] for r in group) for k in p.KEYS]
                    extraction.append([name, lang, arm, len(group), *exact, sum(r["complete"] for r in group)])
                if arm in ("base", "joint", "split"):
                    costs.append([name, lang, arm, *cost(calls, topics, lang, arm)])
            for topic in sorted(topics):
                for side in ("positive", "negative"):
                    subset = {r["policy"]: r for r in selected if r["topic"] == topic and r["side"] == side}
                    def verdict(r):
                        if not r["valid"]:
                            return "invalid"
                        if not r["accepted"]:
                            return "reject"
                        return "accept" if r["complete"] else "partial"
                    results = [verdict(subset[k]) for k in ARMS]
                    if any(v != ("accept" if side == "positive" else "reject") for v in results[1:]):
                        changes.append([topic, lang, side, *results])
    print("# Independent extraction · Qwen 4B\n")
    print("Only split is tested against the pilot gates. Each topic has one positive and one negative.\n")
    ref.table("Set Lang Arm Topics Hits Verified False Pairs Invalid Gate", scores)
    print("## Exact fields per passage decision\n")
    print("A shared question is counted on both alternatives. Span includes negative passages.\n")
    ref.table("Set Lang Arm N Asked-property Asked-unit Observed-property Observed-unit Span", extraction)
    print("## Cases with at least one error in a structured arm\n")
    print("Partial means accepted without the full reference span. Only the indicated half changes from joint in each crossover.\n")
    ref.table("Topic Lang Side Base Joint Passage-only Question-only Split", changes)
    print("## Resource use\n")
    print("Totals are measured. Per-decision means share one question across two passages. "
          "Cold estimates charge a full question per passage. Crossovers add no calls.\n")
    ref.table("Set Lang Arm Calls Capped In In/decision In/cold Out Out/decision Out/cold Sec Sec/decision Sec/cold", costs)
    cfg = archive["settings"]
    print("Model", cfg["model"], "· Ollama", cfg["ollama"], "· Digest", cfg["digest"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--from-run", type=Path)
    parser.add_argument("--archive", type=Path, default=ARCHIVE)
    args = parser.parse_args()
    data = ref.compact(args.from_run, exp.jobs()) if args.from_run else json.loads(args.archive.read_text())
    report(data)
    if args.from_run:
        with args.archive.open("x") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
            f.write("\n")
