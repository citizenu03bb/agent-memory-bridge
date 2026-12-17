"""E2c follow-up. Score candidate order independently of single-result abstention."""
import argparse
import csv
import json
from pathlib import Path
import re

from agent_memory_bridge.graph.core import _fold, _tokens, tfidf
from . import e2c, e2c2
from .e2c2_report import validate

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "rrf.tsv"
CAL = ROOT / "e2c2.json"
ARCHIVE = ROOT / "rrf.json"
INPUTS = (DATA, CAL, e2c2.DATA, e2c2.ORIGINAL, ROOT / "e2c.tsv")
ARMS = ("lexical", "dense", "rrf60", "rrf10", "rrf1")
POLICIES = ("always", "absolute", "margin", "guarded")
NUMBER = re.compile(r"\d|\b(one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|"
                    r"un|une|deux|trois|quatre|cinq|six|sept|huit|neuf|dix|onze|douze)\b")
QUANTITY = re.compile(r"\b(how many|how much|how long|how often|how far|what time|"
                      r"combien|duree|frequence|taille|temperature|capacite|prix|puissance|"
                      r"size|capacity|duration|price|version|port|gigabytes|minutes|seconds|mhz)\b")


def fusion(lexical, dense, k=60, depth=10):
    scores = {}
    for ranking in (lexical, dense):
        for rank, key in enumerate(ranking[:depth], 1):
            scores[key] = scores.get(key, 0) + 1 / (k + rank)
    tie = {key: i for i, key in enumerate(dense)}
    return sorted(scores, key=lambda key: (-scores[key], tie.get(key, len(dense)), key))


def rank(pool, vectors, query, scores):
    """No label arguments. Compute features only for the fused top candidate."""
    lexical = e2c.ranked(e2c.lexical(vectors, set(_tokens(query)), set()))
    dense = e2c.ranked(scores, -1.0)
    orders = dict(lexical=lexical, dense=dense)
    for k in (60, 10, 1):
        orders[f"rrf{k}"] = fusion(lexical, dense, k)
    if not dense:
        return dict(orders=orders, cosine=-1, gap=0, guard=False)
    first = orders["rrf60"][0]
    gap = (scores[first] - max(v for k, v in scores.items() if k != first)) if len(scores) >= 2 else 0
    evidence = not QUANTITY.search(_fold(query)) or bool(NUMBER.search(_fold(pool[first])))
    return dict(orders=orders, cosine=scores[first], gap=round(gap, 6),
                guard=lexical[:1] == dense[:1] and evidence)


def examples(docs, qs, matrix):
    pools = {}
    rows = []
    for (gold, lang, kind, query), scores in zip(qs, matrix, strict=True):
        keys = tuple(sorted(scores))
        if keys not in pools:
            pool = {key: docs[key] for key in keys}
            pools[keys] = pool, tfidf(pool)
        row = rank(*pools[keys], query, scores)
        rows.append(dict(**row, gold=gold, kind=kind))
    return rows


def decision(row, policy, threshold=None):
    if not row["orders"]["rrf60"]:
        return False
    if policy == "always":
        return True
    if policy == "absolute":
        return row["cosine"] >= 0.6
    if policy not in ("margin", "guarded"):
        raise ValueError(policy)
    return (threshold is not None and row["gap"] > 0 and row["gap"] >= threshold
            and (policy == "margin" or row["guard"]))


def evaluate_gate(rows, policy, threshold=None):
    counts = dict(correct=0, wrong=0, abstained=0, missing_detail=0, unrelated=0, other=0)
    for row in rows:
        accepted = decision(row, policy, threshold)
        if row["gold"] is None:
            if accepted:
                kind = row["kind"]
                counts[kind if kind in ("missing_detail", "unrelated") else "other"] += 1
        elif not accepted:
            counts["abstained"] += 1
        elif row["orders"]["rrf60"][0] == row["gold"]:
            counts["correct"] += 1
        else:
            counts["wrong"] += 1
    counts["fp"] = sum(counts[k] for k in ("missing_detail", "unrelated", "other"))
    return counts


def calibrate(rows):
    if len(rows) != 36 or sum(r["gold"] is None for r in rows) != 24:
        raise ValueError("Unexpected calibration split")
    selected = {}
    for policy in ("margin", "guarded"):
        options = []
        for n in range(201):
            result = evaluate_gate(rows, policy, n / 100)
            if result["fp"] <= 1:
                options.append((-result["correct"], result["wrong"], n / 100))
        selected[policy] = min(options)[2] if options else None
    return selected


def aggregate(rows, cutoffs):
    rankings = {}
    for arm in ARMS:
        diff = [int(r["gold"] in r["orders"][arm][:3]) - int(r["gold"] in r["orders"]["dense"][:3])
                for r in rows if r["gold"] is not None]
        m = e2c.metrics(rows, arm)
        rankings[arm] = dict(top1=m["top1"], top3=m["top3"], mrr=m["mrr"],
                             gains=diff.count(1), losses=diff.count(-1))
    return dict(positives=len(diff), negatives=len(rows)-len(diff), rankings=rankings,
                gates={p: evaluate_gate(rows, p, cutoffs.get(p)) for p in POLICIES})


def fresh():
    docs, qs = {}, []
    with DATA.open(encoding="utf-8") as f:
        for record in csv.DictReader(f, delimiter="\t"):
            key = record["id"]
            docs[key] = record["note"]
            for kind in ("query", "missing_detail", "unrelated"):
                qs.append((key if kind == "query" else None, record["lang"], kind, record[kind]))
    return docs, qs


def calibration():
    frozen = json.loads(CAL.read_text())
    validate(frozen)
    docs, _ = e2c.synthetic()
    rows = examples(docs, e2c2.queries("cal"), frozen["cal"])
    return rows, calibrate(rows)


def run(history=None):
    _, cutoffs = calibration()
    print("Frozen calibration:", cutoffs, flush=True)
    digest = {m["name"]: m["digest"] for m in e2c2.rpc("tags")["models"]}.get(e2c2.MODEL)
    if not digest or digest != json.loads(CAL.read_text())["digest"]:
        raise ValueError("Local model differs from calibration model")
    docs, qs = fresh()
    data = dict(inputs={p.name: e2c.sha(p) for p in INPUTS}, cutoffs=cutoffs,
                model=e2c2.MODEL, digest=digest, ollama=e2c2.rpc("version")["version"],
                matrix=e2c2.semantic(docs, qs))
    if history:
        docs, qs, scopes = e2c.history(history)
        scores = e2c2.semantic(docs, qs, scopes)
        data["history"] = aggregate(examples(docs, qs, scores), cutoffs)
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--history", type=Path, help="Optional private local-only aggregate")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Choose a fresh output path")
    results = run(args.history)
    args.output.parent.mkdir(exist_ok=True, parents=True)
    with args.output.open("x") as stream:
        json.dump(results, stream, indent=2)
        stream.write("\n")
