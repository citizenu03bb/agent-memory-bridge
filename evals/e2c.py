"""E2c: offline candidate retrieval, no prompts or model downloads."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import re
from statistics import median
from time import perf_counter

from agent_memory_bridge.core import parse_frontmatter
from agent_memory_bridge.config import get_neutral_notes_dir
from agent_memory_bridge.graph.core import _STOP, tfidf as bridge_tfidf


# Frozen E2c lexical reference. Keep archived rankings reproducible.
def _tokens(text):
    text = re.sub(r'`[^`]*`', ' ', text)
    text = re.sub(r'\[\[[a-z0-9_-]+\]\]', ' ', text)
    return [t for t in re.findall(r'[a-zA-Z][a-zA-Z0-9_]{2,}', text.lower()) if t not in _STOP]


def tfidf(docs):
    return bridge_tfidf(docs, tokenize=_tokens)


ROOT = Path(__file__).resolve().parent
MODEL = Path.home() / ".cache/chroma/onnx_models/all-MiniLM-L6-v2/onnx"
FILES = ("e2c.tsv", "e2c_negative.tsv", "e2c_aliases.json")
ARMS = ("lexical", "aliases", "dense", "fallback", "dense30", "dense50")
GROUPS = json.loads((ROOT / FILES[2]).read_text())
PATTERNS = [(re.compile(r"(?<!\w)(?:" + "|".join(map(re.escape, group)) + r")(?!\w)", re.I),
             set(_tokens(" ".join(group)))) for group in GROUPS]


def sha(path):
    with path.open("rb") as stream:
        digest = hashlib.sha256()
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
        return digest.hexdigest()


def synthetic():
    docs, queries = {}, []
    with (ROOT / FILES[0]).open(encoding="utf-8") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            key = row["id"]
            docs[key] = row["note"]
            if set(_tokens(row["paraphrase"])) & set(_tokens(row["note"])):
                raise ValueError(f"Unexpected lexical overlap in {key}")
            for group in ("literal", "paraphrase"):
                queries.append((key, row["lang"], group, row[group]))
    with (ROOT / FILES[1]).open(encoding="utf-8") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            queries.append((None, row["lang"], "negative", row["query"]))
    return docs, queries


def history(path):
    docs, scopes, queries = {}, {}, []
    for p in sorted(get_neutral_notes_dir().glob("*.md")):
        meta, body = parse_frontmatter(p.read_text(encoding="utf-8"))
        scopes[p.stem] = str(meta.get("scope", "shared")).casefold()
        docs[p.stem] = str(meta.get("title", "")) + " " + body
    for i, line in enumerate(path.read_text().splitlines(), 1):
        project, task, fragment = line.split("|")
        keys = [k for k in docs if fragment in k]
        if len(keys) != 1:
            raise ValueError(f"Ambiguous or missing historical row {i}")
        queries.append((keys[0], project.casefold(), "historical", task))
    return docs, queries, scopes


def expansion(query):
    original = set(_tokens(query))
    extra = set()
    for pattern, words in PATTERNS:
        if pattern.search(query):
            extra.update(words)
    return original, extra - original


def lexical(vectors, original, extra):
    scores = {}
    weights = dict.fromkeys(extra, 0.5)
    weights.update(dict.fromkeys(original, 1.0))
    for key, vec in vectors.items():
        score = sum(weights[t] * (vec[t] + 0.1) for t in sorted(weights.keys() & vec.keys()))
        if score > 0:
            scores[key] = score
    return scores


class Encoder:
    def __init__(self, path):
        import numpy as np
        import onnxruntime as rt
        import tokenizers
        self.np = np
        cfg = rt.SessionOptions()
        cfg.intra_op_num_threads = 2
        cfg.inter_op_num_threads = 1
        self.session = rt.InferenceSession(str(path / "model.onnx"), cfg, providers=["CPUExecutionProvider"])
        self.tok = tokenizers.Tokenizer.from_file(str(path / "tokenizer.json"))
        self.tok.no_padding()
        self.tok.enable_truncation(max_length=256, stride=48)
        self.info = dict(numpy=np.__version__, onnxruntime=rt.__version__, tokenizers=tokenizers.__version__,
                         files={name: sha(path / name) for name in ("model.onnx", "tokenizer.json")})

    def encode(self, text):
        np = self.np
        encoded = self.tok.encode(text)
        vectors = []
        for chunk in [encoded, *encoded.overflowing]:
            ids = np.array([chunk.ids], dtype=np.int64)
            mask = np.array([chunk.attention_mask], dtype=np.int64)
            out = self.session.run(None, {"input_ids": ids, "attention_mask": mask,
                                          "token_type_ids": np.zeros_like(ids)})[0]
            mean = (out[0] * mask[0, :, None]).sum(axis=0) / mask.sum()
            vectors.append(mean / max(np.linalg.norm(mean), 1e-12))
        return np.stack(vectors)


class OllamaEncoder:
    """Optional replication on synthetic data only. Require a local installed model."""
    def __init__(self):
        import numpy as np
        from .run import local
        self.np = np
        self.local = local
        self.model = "embeddinggemma:latest"
        models = {m["name"]: m["digest"] for m in local("tags")["models"]}
        self.info = dict(model=self.model, digest=models[self.model],
                         ollama=local("version")["version"], numpy=np.__version__)

    def encode(self, text):
        result = self.local("embed", dict(model=self.model, input=text, truncate=False,
                                          options=dict(num_gpu=0), keep_alive="1m"))
        matrix = self.np.asarray(result["embeddings"], dtype=float)
        return matrix / self.np.linalg.norm(matrix, axis=1, keepdims=True)


def ranked(scores, minimum=0):
    return [k for k in sorted(scores, key=lambda k: (-scores[k], k)) if scores[k] >= minimum]


def ranks(plain, expanded, dense):
    aliases = ranked(expanded)
    semantic = ranked(dense, 0.4)
    return dict(lexical=ranked(plain), aliases=aliases, dense=semantic,
                fallback=aliases or semantic, dense30=ranked(dense, 0.3), dense50=ranked(dense, 0.5))


def milliseconds(start):
    return (perf_counter() - start) * 1000


def evaluate(encoder, docs, queries, scopes=None):
    start = perf_counter()
    pools = {}
    for _, project, _, _ in queries:
        if project not in pools:
            pools[project] = tfidf({k: text for k, text in docs.items()
                                    if not scopes or scopes[k] in ("shared", "project:" + project)})
    lexical_ms = milliseconds(start)
    start = perf_counter()
    embeddings = {k: encoder.encode(text) for k, text in docs.items() if any(k in pool for pool in pools.values())}
    dense_ms = milliseconds(start)
    rows = []
    for index, (gold, project, group, query) in enumerate(queries):
        pool = pools[project]
        start = perf_counter()
        terms = set(_tokens(query))
        plain = lexical(pool, terms, set())
        t1 = milliseconds(start)
        start = perf_counter()
        terms, extra = expansion(query)
        expanded = lexical(pool, terms, extra)
        t2 = milliseconds(start)
        start = perf_counter()
        q = encoder.encode(query)
        # Score on the archived precision to preserve ties and threshold decisions.
        scores = {k: round(float((embeddings[k] @ q.T).max()), 6) for k in pool}
        t3 = milliseconds(start)
        orders = ranks(plain, expanded, scores)
        rows.append(dict(index=index, group=group, lang=project, gold=gold,
                         covered=bool(extra), orders=orders,
                         cosine=scores,
                         times=[t1, t2, t3]))
    timings = dict(lexical_index_ms=round(lexical_ms, 2), dense_index_ms=round(dense_ms, 2),
                   median_query_ms=[round(median(r["times"][i] for r in rows), 3) for i in range(3)])
    return rows, timings


def metrics(rows, arm):
    positions = [r["orders"][arm].index(r["gold"]) + 1 if r["gold"] in r["orders"][arm] else 0
                 for r in rows if r["gold"] is not None]
    fp = sum(bool(r["orders"][arm]) for r in rows if r["gold"] is None)
    return dict(top1=positions.count(1), top3=sum(0 < p <= 3 for p in positions),
                mrr=round(sum(1 / p for p in positions if p) / max(1, len(positions)), 3), fp=fp)


def changes(rows, arm):
    differences = [int(r["gold"] in r["orders"][arm][:3])
                   - int(r["gold"] in r["orders"]["lexical"][:3])
                   for r in rows if r["gold"] is not None]
    return dict(gains=differences.count(1), losses=differences.count(-1))


def private_summary(encoder, path):
    docs, queries, scopes = history(path)
    rows, _ = evaluate(encoder, docs, queries, scopes)
    return dict(notes=len(docs), queries=len(rows), scores={a: {**metrics(rows, a), **changes(rows, a)} for a in ARMS})


def run(model, private=None, ollama=False):
    if private and ollama:
        raise ValueError("Private history is restricted to in-process ONNX.")
    start = perf_counter()
    encoder = OllamaEncoder() if ollama else Encoder(model)
    load_ms = milliseconds(start)
    encoder.encode("warm up")
    rows, timing = evaluate(encoder, *synthetic())
    result = dict(encoder=encoder.info, inputs={name: sha(ROOT / name) for name in FILES},
                  timing=dict(load_ms=round(load_ms, 2), **timing), rows=rows)
    if private:
        result["history"] = private_summary(encoder, private)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", type=Path, default=MODEL)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--history", type=Path)
    mode.add_argument("--ollama", action="store_true", help="Synthetic EmbeddingGemma replication only")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = run(args.model, args.history, args.ollama)
    args.output.parent.mkdir(exist_ok=True, parents=True)
    with args.output.open("x") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
        f.write("\n")
