"""Rescore frozen E2c candidates without encoders or private data."""
import argparse
import json
from pathlib import Path

from .e2c import ARMS, FILES, ROOT, changes, expansion, lexical, metrics, ranks, sha, synthetic
from agent_memory_bridge.graph.core import tfidf


def validate(data):
    docs, queries = synthetic()
    if data["inputs"] != {name: sha(ROOT / name) for name in FILES}:
        raise ValueError("Dataset changed")
    if len(queries) != len(data["rows"]):
        raise ValueError("Incomplete run")
    vectors = tfidf(docs)
    for i, (row, (gold, lang, group, query)) in enumerate(zip(data["rows"], queries)):
        terms, extra = expansion(query)
        if (row["index"], row["gold"], row["lang"], row["group"], row["covered"]) != (
                i, gold, lang, group, bool(extra)):
            raise ValueError(f"Unexpected query metadata at {i}")
        if set(row["cosine"]) != set(docs) or not all(-1.00001 <= x <= 1.00001 for x in row["cosine"].values()):
            raise ValueError(f"Invalid candidate scores at {i}")
        expected = ranks(lexical(vectors, terms, set()), lexical(vectors, terms, extra), row["cosine"])
        if row["orders"] != expected:
            raise ValueError(f"Inconsistent ordering at {i}")


def report(mini, gemma):
    for data in (mini, gemma):
        validate(data)
    if "history" in gemma:
        raise ValueError("Unexpected private results in synthetic replication")
    print("# E2c · local retrieval\n")
    print("## Synthetic collection\n")
    print("Top 1, top 3 and MRR cover 48 positives. Gains and losses compare top 3 against lexical."
          " False returns count unsupported questions with at least one result.\n")
    print("| Ranker | Top 1 | Top 3 | MRR | Gains | Losses | False returns /12 |")
    print("|---|---:|---:|---:|---:|---:|---:|")
    arms = [("TF-IDF", mini, "lexical"), ("Aliases", mini, "aliases")]
    for name, run in [("MiniLM", mini), ("EmbeddingGemma", gemma)]:
        for arm, suffix in [("dense", "0.40"), ("fallback", "fallback"), ("dense30", "0.30"), ("dense50", "0.50")]:
            arms.append((f"{name} {suffix}", run, arm))
    for label, run, arm in arms:
        m = {**metrics(run["rows"], arm), **changes(run["rows"], arm)}
        print(f"| {label} | {m['top1']} | {m['top3']} | {m['mrr']:.3f} | {m['gains']} | {m['losses']} | {m['fp']} |")

    print("\n## Top-three hits by group and negative returns by language\n")
    print("| Ranker | Literal /24 | EN paraphrase /12 | FR paraphrase /12 | Expanded /14 | Unexpanded /10 | EN false /6 | FR false /6 |")
    print("|---|---:|---:|---:|---:|---:|---:|---:|")
    for label, run, arm in arms:
        rows = run["rows"]
        paraphrases = [r for r in rows if r["group"] == "paraphrase"]
        values = [metrics([r for r in rows if r["group"] == "literal"], arm)["top3"]]
        values += [metrics([r for r in paraphrases if r["lang"] == lang], arm)["top3"] for lang in ("en", "fr")]
        values += [metrics([r for r in paraphrases if r["covered"] == value], arm)["top3"] for value in (True, False)]
        values += [metrics([r for r in rows if r["lang"] == lang], arm)["fp"] for lang in ("en", "fr")]
        print("| " + " | ".join(map(str, [label, *values])) + " |")
    print("\nThreshold-free diagnostic on paraphrases only (always returns candidates)\n")
    for name, run in [("MiniLM", mini), ("EmbeddingGemma", gemma)]:
        hits = sum(r["gold"] in sorted(r["cosine"], key=r["cosine"].get, reverse=True)[:3]
                   for r in run["rows"] if r["group"] == "paraphrase")
        print(f"- {name} retrieves {hits}/24 in its first three.")
    if "history" in mini:
        h = mini["history"]
        print(f"\n## Private aggregate · {h['queries']} queries, {h['notes']} neutral notes before scope filtering\n")
        print("| Ranker | Top 1 | Top 3 | MRR | Gains | Losses |\n|---|---:|---:|---:|---:|---:|")
        for arm in ARMS:
            m = h["scores"][arm]
            print(f"| {arm} | {m['top1']} | {m['top3']} | {m['mrr']:.3f} | {m['gains']} | {m['losses']} |")
    print("\n## Synthetic timings in milliseconds\n")
    print("| Run | TF-IDF index | Dense index | TF-IDF query | Alias query | Dense query |\n|---|---:|---:|---:|---:|---:|")
    for name, data in [("MiniLM", mini), ("EmbeddingGemma", gemma)]:
        t = data["timing"]
        print("| " + " | ".join(map(str, [name, t["lexical_index_ms"], t["dense_index_ms"], *t["median_query_ms"]])) + " |")
    print("\nWarm median scoring, excluding sorting. CPU, one query at a time. Ollama includes loopback overhead.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--mini", type=Path, default=ROOT / "e2c-minilm.json")
    parser.add_argument("--gemma", type=Path, default=ROOT / "e2c-gemma.json")
    args = parser.parse_args()
    report(json.loads(args.mini.read_text()), json.loads(args.gemma.read_text()))
