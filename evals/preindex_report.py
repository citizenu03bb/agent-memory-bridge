"""Offline preindex replay, lifecycle assertions and amortized usage."""
import argparse
from collections import Counter
import json
from math import fsum
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from . import independent_report as old
from . import multifact as new
from . import properties_report as ref
from .preindex_lifecycle import lifecycle
from .preindex import Index, Passage, Version, facts
from .run import signature


def versions(data):
    cfg = data["settings"]
    result = {}
    for lang in ("fr", "en"):
        contract = lang + "-passage"
        prefixes = {j["prompt"].split("Passage: ")[0] for j in data["jobs"] if j["contract"] == contract}
        if len(prefixes) != 1:
            raise ValueError("Mixed prompts")
        result[lang] = Version(cfg["digest"], signature(sorted(prefixes), cfg["options"]),
                               signature(cfg["schemas"][contract], {}))
    return result


def validated(data):
    cfg = new.config(json.loads(ref.ARCHIVE.read_text())["settings"])
    if (data["jobs"] != new.jobs() or data["settings"] != cfg
            or signature(data["jobs"], cfg) != data["fingerprint"]):
        raise ValueError("Unexpected multi-fact settings or prompts")
    calls = {r["id"]: r for r in data["rows"]}
    if len(calls) != len(data["rows"]) or set(calls) != {j["id"] for j in new.jobs()}:
        raise ValueError("Missing or duplicate calls")
    return calls


def gold(c):
    expected = set()
    for sentence in c["passage"].split(". "):
        entity = "Atlas" if "Atlas" in sentence else "Boreal"
        prop = c["asked"] if (entity == "Atlas") == (c["side"] == "positive") else c["other"]
        value, unit = re.search(r"(\d+) (min|px|h|Wh|W)\b", sentence).groups()
        expected.add((entity, new.p.labels(c["lang"])[prop], value, unit))
    return expected


def fact_key(f):
    return f["entity"], f["observed_property"], f["value"], f["observed_unit"]


def replay(data, calls, cases, db, multi):
    version = versions(data)
    cases = {"-".join((c["topic"], c["lang"], c["side"])): c for c in cases}
    sources = {key: Passage(c["passage"], c["lang"]) for key, c in cases.items()}
    raw = {p: calls[key + "-passage"]["response"] for key, p in sources.items()}
    counts = Counter()

    def extract(passage):
        counts["build"] += 1
        return facts(passage, raw[passage], multi)

    if db.refresh(sources, version, extract).result() != len(sources):
        raise ValueError("Incomplete cold build")
    if db.refresh(sources, version, extract).result() or counts["build"] != len(sources):
        raise ValueError("Repeated passage inference")
    cache = db.lookup(sources, version, sources)
    decisions = {}
    for key, c in cases.items():
        if c["side"] != "positive":
            continue
        prefix = key.removesuffix("positive")
        ranked = [prefix + side for side in ("positive", "negative")]

        def question():
            counts["queries"] += 1
            q = json.loads(calls[prefix + "shared-question"]["response"])
            if multi and (not isinstance(q, dict) or set(q) != {*new.split.FIELDS["question"], "entity"}
                          or not isinstance(q["entity"], str) or not q["entity"]
                          or q["entity"] not in c["question"]):
                return None
            return q

        hits = db.annotate(sources, version, ranked, question)
        if list(hits) != ranked or any(cache[k] is None for k in ranked):
            raise ValueError("Lost lexical candidates or missing cache")
        for k, matches in hits.items():
            decisions[k] = bool(matches)
            if multi:
                expected = gold(cases[k])
                counts["stored"] += len(cache[k])
                counts["recovered"] += len({fact_key(f) for f in cache[k]} & expected)
                if k == key and matches and all(fact_key(f) == ("Atlas", new.p.labels(c["lang"])[c["asked"]],
                                                               c["value"], c["unit"]) for f in matches):
                    counts["verified"] += 1
        counts["hits"] += decisions[key]
        counts["false"] += decisions[ranked[1]]
        counts["pairs"] += decisions[key] and not decisions[ranked[1]]
    if counts["queries"] * 2 != len(sources):
        raise ValueError("Unexpected question count")
    return decisions, counts


def usage(calls, ids, n):
    selected = [calls[k] for k in ids]
    questions = [r for r in selected if r["id"].endswith("-question")]
    return [len(selected) * n, len(selected) + (n - 1) * len(questions),
            *[round(v, 2) for metric in ("tokens", "seconds")
              for aggregate in [fsum if metric == "seconds" else sum]
              for total, q in [(aggregate(cost(r, metric) for r in selected), aggregate(cost(r, metric) for r in questions))]
              for v in (n * total, total + (n - 1) * q)]]


def cost(r, metric):
    return r["seconds"] if metric == "seconds" else r["input_tokens"] + r["output_tokens"]


def diagnostics(calls):
    """Post-run field checks, independent of production decisions."""
    for lang in ("en", "fr"):
        numeric = stored = exact = questions = total = 0
        for c in new.cases():
            if c["lang"] != lang:
                continue
            prefix = c["topic"] + "-" + lang + "-"
            if c["side"] == "positive":
                q = json.loads(calls[prefix + "shared-question"]["response"])
                questions += q == dict(requested_property=new.p.labels(lang)[c["asked"]],
                                       requested_unit=c["unit"], entity="Atlas")
            raw = calls[prefix + c["side"] + "-passage"]["response"]
            total += len(json.loads(raw)["facts"])
            entries = facts(Passage(c["passage"], lang), raw, True)
            stored += len(entries)
            numeric += sum(f["entity"].isdigit() for f in entries)
            exact += len({fact_key(f) for f in entries} & gold(c))
        yield [lang, questions, total, stored, numeric, exact]


def report(data):
    original = json.loads(old.ARCHIVE.read_text())
    archive_calls = old.validate(original)
    expected = {"-".join((r["topic"], r["lang"], r["side"])): r["accepted"]
                for r in old.evaluate(archive_calls) if r["policy"] == "split"}
    scores, costs, breakdown = [], [], []
    for label, archive, calls, cases, multi in (
            ("single", original, archive_calls, list(new.split.cases()), False),
            ("multi", data, validated(data), list(new.cases()), True)):
        with TemporaryDirectory() as tmp:
            db = Index(Path(tmp) / "index.sqlite")
            try:
                decisions, counts = replay(archive, calls, cases, db, multi)
            finally:
                db.close()
        if not multi and decisions != expected:
            raise ValueError("Changed decisions")
        scores.append([label, *[counts[k] for k in ("build", "queries", "hits", "false", "pairs")]])
        for lang in ("en", "fr"):
            pos = [k for k in decisions if k.endswith(lang + "-positive")]
            neg = [k.replace("positive", "negative") for k in pos]
            breakdown.append([label, lang, len(pos), sum(decisions[k] for k in pos),
                              sum(decisions[k] for k in neg),
                              sum(decisions[a] and not decisions[b] for a, b in zip(pos, neg))])
        ids = [j["id"] for j in archive["jobs"] if j["id"].endswith(("-question", "-passage"))]
        for n in (1, 2, 10):
            costs.append([label, n, *usage(calls, ids, n)])
    print("# Incremental preindex pilot\n")
    print("All 64 archived decisions matched direct split verification. Each unchanged refresh extracted zero passages.\n")
    ref.table("Set Build-calls Questions Hits False Pairs", scores)
    ref.table("Set Language Questions Hits False Pairs", breakdown)
    print(f"Multi-fact recovery: {counts['recovered']}/32 expected tuples among {counts['stored']} stored facts. "
          f"Verified positives: {counts['verified']}/8. Capped calls: {sum(c['stop']=='length' for c in calls.values())}.\n")
    print("## Post-run diagnostics · multi-fact extraction\n")
    print("Numeric entities are counted among stored facts. Both expected entities are names.\n")
    ref.table("Language Exact-questions/4 Generated Stored Numeric-entities Exact-facts/16", diagnostics(calls))
    print("## Lifecycle replay on archived passages\n")
    ref.table("Change Visible Misses-before-sync Extra-extractions",
              lifecycle(list(new.split.cases()), archive_calls, versions(original)))
    print("## Projected totals including the initial build\n")
    ref.table("Set Sweeps Direct-calls Indexed-calls Direct-tokens Indexed-tokens Direct-sec Indexed-sec", costs)
    print("Direct reuses each question across two candidates. Indexed reuses passages across sweeps. "
          "Seconds are summed model-call estimates from the original runs, excluding storage and scheduling.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--collect", type=Path)
    parser.add_argument("--archive", type=Path, default=new.ARCHIVE)
    args = parser.parse_args()
    data = ref.compact(args.collect, new.jobs()) if args.collect else json.loads(args.archive.read_text())
    report(data)
    if args.collect:
        with args.archive.open("x") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
            f.write("\n")
