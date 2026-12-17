"""Offline lexical comparison and local-only EmbeddingGemma operating point."""
import argparse
import csv
from http.client import HTTPConnection
import json
import math
from pathlib import Path

from agent_memory_bridge.graph.core import _tokens, tfidf
from . import e2c

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "e2c2.tsv"
ORIGINAL = ROOT / "e2c-gemma.json"
MODEL = "embeddinggemma:latest"
ARMS = ("old", "new", "at40", "selected")


def queries(split):
    rows = []
    with DATA.open(encoding="utf-8") as f:
        for record in csv.DictReader(f, delimiter="\t"):
            if record["split"] == split:
                for kind in ("query", "missing_detail", "unrelated"):
                    gold = record["id"] if kind == "query" else None
                    rows.append((gold, record["lang"], kind, record[kind]))
    return rows


def rpc(endpoint, data=None):
    """Fixed loopback socket. No redirects, proxies, or logging of request text."""
    conn = HTTPConnection("127.0.0.1", 11434, timeout=90)
    try:
        conn.request("GET" if data is None else "POST", "/api/" + endpoint,
                     None if data is None else json.dumps(data).encode(), {"Content-Type": "application/json"})
        response = conn.getresponse()
        if response.status != 200:
            raise RuntimeError(f"Local encoder returned HTTP {response.status}")
        return json.load(response)
    finally:
        conn.close()


def windows(text):
    start = 0
    while True:
        yield text[start:start + 1200]
        if start + 1200 >= len(text):
            break
        start += 1040


def encode(text):
    result = []
    for chunk in windows(text):
        data = rpc("embed", dict(model=MODEL, input=chunk, truncate=False,
                                 options=dict(num_gpu=0), keep_alive="1m"))
        vector, = data["embeddings"]
        norm = math.sqrt(math.fsum(x*x for x in vector))
        if not math.isfinite(norm) or not norm:
            raise ValueError("Invalid local embedding")
        result.append([x / norm for x in vector])
    return result


def semantic(docs, qs, scopes=None):
    def allowed(key, project):
        return scopes is None or scopes[key] in ("shared", "project:" + project)
    vectors = {k: encode(text) for k, text in docs.items() if any(allowed(k, q[1]) for q in qs)}
    rows = []
    for _, project, _, query in qs:
        q = encode(query)
        scores = {}
        for k, vecs in vectors.items():
            if allowed(k, project):
                scores[k] = round(max(math.fsum(x*y for x, y in zip(v, u, strict=True))
                                      for v in vecs for u in q), 6)
        rows.append(scores)
    return rows


def at(qs, scores, threshold):
    return [dict(gold=q[0], orders={"d": e2c.ranked(s, threshold) if threshold is not None else []})
            for q, s in zip(qs, scores, strict=True)]


def calibrate(qs, scores):
    if sum(q[0] is None for q in qs) != 24 or len(qs) != 36:
        raise ValueError("Calibration requires 12 positives and 24 negatives")
    sweep = []
    for n in range(30, 91):
        threshold = n / 100
        sweep.append(dict(cutoff=threshold, **e2c.metrics(at(qs, scores, threshold), "d")))
    eligible = [r for r in sweep if r["fp"] <= 1]
    best = min(eligible, key=lambda r: (-r["top3"], -r["top1"], r["cutoff"]), default=None)
    return best["cutoff"] if best else None, sweep


def compare(docs, qs, scores, threshold):
    rows = []
    pools = {}
    for (gold, lang, kind, query), scores_for_query in zip(qs, scores, strict=True):
        keys = tuple(sorted(scores_for_query))
        if keys not in pools:
            pool = {k: docs[k] for k in keys}
            pools[keys] = e2c.tfidf(pool), tfidf(pool)
        old, new = pools[keys]
        orders = dict(old=e2c.ranked(e2c.lexical(old, set(e2c._tokens(query)), set())),
                      new=e2c.ranked(e2c.lexical(new, set(_tokens(query)), set())),
                      at40=e2c.ranked(scores_for_query, 0.4),
                      selected=e2c.ranked(scores_for_query, threshold) if threshold is not None else [])
        rows.append(dict(gold=gold, lang=lang, kind=kind, orders=orders))
    return rows


def aggregate(rows):
    out = {}
    for name in ARMS:
        diff = [int(r["gold"] in r["orders"][name][:3]) - int(r["gold"] in r["orders"]["new"][:3])
                for r in rows if r["gold"] is not None]
        out[name] = dict(**e2c.metrics(rows, name), gains=diff.count(1), losses=diff.count(-1))
    return out


def private(path, threshold):
    docs, qs, scopes = e2c.history(path)
    scores = semantic(docs, qs, scopes)
    rows = compare(docs, qs, scores, threshold)
    return dict(notes=len(docs), queries=len(qs), scores=aggregate(rows),
                diagnostic=dict(no_cutoff=e2c.metrics(at(qs, scores, -1), "d"),
                                nonempty=sum(bool(r["orders"]["selected"]) for r in rows),
                                max_gold=max(s.get(q[0], -1) for q, s in zip(qs, scores, strict=True))))


def run(history=None):
    previous = json.loads(ORIGINAL.read_text())["encoder"]
    digest = {m["name"]: m["digest"] for m in rpc("tags")["models"]}.get(MODEL)
    if not digest or digest != previous["digest"]:
        raise ValueError("Expected the installed E2c EmbeddingGemma digest")
    docs, _ = e2c.synthetic()
    calibration = queries("cal")
    scores = semantic(docs, calibration)
    threshold, sweep = calibrate(calibration, scores)
    print("Fixed on calibration:", threshold, flush=True)
    data = dict(model=MODEL, digest=digest, ollama=rpc("version")["version"],
                inputs={p.name: e2c.sha(p) for p in (DATA, ORIGINAL, ROOT / "e2c.tsv")},
                cal=scores, threshold=threshold, sweep=sweep,
                val=semantic(docs, queries("val")))
    if history:
        data["history"] = private(history, threshold)
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--history", type=Path, help="Optional private manifest for local Ollama only")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Choose a fresh output path")
    data = run(args.history)
    args.output.parent.mkdir(exist_ok=True, parents=True)
    with args.output.open("x") as stream:
        json.dump(data, stream, indent=2)
        stream.write("\n")
