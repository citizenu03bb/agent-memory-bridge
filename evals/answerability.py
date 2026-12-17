"""One independent, constrained judgment per synthetic question/passage."""
import argparse
import csv
import json
from pathlib import Path
import random
import time

from . import e2c, rrf
from .bis import MODELS
from .run import OPTIONS, ROOT, append, local, signature

DATA = ROOT / "answerability.tsv"
DEFAULT = ROOT / "runs" / "answerability.jsonl"
SCHEMA = {"type": "object", "properties": {"answerable": {"type": "boolean"},
                                           "quote": {"type": "string"}},
          "required": ["answerable", "quote"], "additionalProperties": False}
INSTRUCTION = (
    "Does the passage explicitly give the specific fact requested by the question? "
    "Use only the passage. Matching the topic is not enough. Do not guess. "
    "If it answers the question, set answerable to true and copy the shortest exact "
    "supporting phrase from the passage into quote, in the original language. "
    "Otherwise set answerable to false and quote to an empty string.\n"
)


def cases():
    archived = json.loads(rrf.ARCHIVE.read_text())
    if archived["inputs"][rrf.DATA.name] != e2c.sha(rrf.DATA):
        raise ValueError("Original topics changed")
    docs, qs = rrf.fresh()
    ranked = rrf.examples(docs, qs, archived["matrix"])
    with DATA.open(encoding="utf-8") as f:
        variants = list(csv.DictReader(f, delimiter="\t"))
    if [v["id"] for v in variants] != list(docs):
        raise ValueError("Variant mismatch")
    for i, ((_, lang, kind, query), row) in enumerate(zip(qs, ranked, strict=True)):
        variant = variants[i // 3]
        topic = variant["id"]
        winner = row["orders"]["rrf60"][0]
        if kind != "unrelated" and winner != topic:
            raise ValueError("Unmatched original passage")
        base = dict(topic=topic, lang=lang, kind=kind, question=query)
        yield dict(**base, id=f"{topic}-{kind}-a", original=True, passage=docs[winner],
                   span=variant["original_span"] if kind == "query" else None)
        if kind != "unrelated":
            yield dict(**base, id=f"{topic}-{kind}-b", original=False, passage=variant["alternate_passage"],
                       span=variant["alternate_span"] if kind == "missing_detail" else None)


def jobs():
    items = [dict(id=c["id"], prompt=INSTRUCTION + "Passage: " + c["passage"] +
                  "\nQuestion: " + c["question"]) for c in cases()]
    random.Random(42).shuffle(items)
    return items


def run(path):
    inputs = jobs()
    installed = {m["name"]: m["digest"] for m in local("tags")["models"]}
    settings = dict(models={m: installed[m] for m in MODELS}, ollama=local("version")["version"],
                    schema=SCHEMA, options={**OPTIONS, "num_predict": 128}, thinking={"qwen3:0.6b": False},
                    inputs={p.name: e2c.sha(p) for p in (DATA, rrf.DATA, rrf.ARCHIVE)})
    fingerprint = signature(inputs, settings)
    path.parent.mkdir(parents=True, exist_ok=True)
    done = set()
    if path.exists():
        for line in path.read_text().splitlines():
            row = json.loads(line)
            key = row["model"], row["id"]
            if row["fingerprint"] != fingerprint or key in done:
                raise ValueError("Changed inputs or duplicate. Use a fresh output.")
            done.add(key)
    for model in MODELS:
        for i, job in enumerate(inputs, 1):
            if (model, job["id"]) in done:
                continue
            request = dict(model=model, stream=False, format=SCHEMA, prompt=job["prompt"],
                           options=settings["options"], keep_alive="1m")
            if model in settings["thinking"]:
                request["think"] = settings["thinking"][model]
            start = time.monotonic()
            res = local("generate", request)
            append(path, dict(**job, settings=settings, fingerprint=fingerprint,
                              model=model, response=res["response"], stop=res.get("done_reason"),
                              seconds=round(time.monotonic() - start, 3),
                              input_tokens=res["prompt_eval_count"], output_tokens=res["eval_count"]))
            if i % 20 == 0:
                print(model, i, "/", len(inputs), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=DEFAULT)
    run(parser.parse_args().output)
