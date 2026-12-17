"""Frozen external-label probes. Keep all source text in ignored runs."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import random
import re
from urllib.request import urlopen

from . import transfer as t

ROOT = t.study.p.ROOT
RUNS = ROOT / "runs" / "e3"
ARCHIVE = ROOT / "e3.json"
CLARIQ = "https://raw.githubusercontent.com/aliannejadi/ClariQ/46885a544581a0af8aff0681d29e4971807e2912/data/"
TEMP = "https://huggingface.co/datasets/Bhawna/TempAmbiQA/resolve/ba7839ca206d7b68d4d5322e8c286b649d8da587/TempAmbiQA.json"
FILES = {
    "train.tsv": (CLARIQ+"train.tsv", "65d3da13b2d6ea77e7eaa45290894ffc162a5bd000e7640decd1b0a272a6e9d1"),
    "dev.tsv": (CLARIQ+"dev.tsv", "68d2a5f87eab73721979b5f45f64099a9b2f080db1d0ce4b979d9daa4249906e"),
    "temp.json": (TEMP, "e71fa96f389e45d73c61915461f9b0b3f6207e956fd5b3eb72d19c66cfee9942"),
}
TASKS = {
    "clariq": "Does this search request strongly need a clarifying question before searching? "
              "Set positive to true if the intent is broad or unclear enough that clarification would materially "
              "change the results. Set false if a useful focused search is possible as written or clarification is minor.",
    "temp": "Is the question temporally ambiguous? Set positive to true if different reasonable reference times "
            "could yield different correct answers because the time frame is unspecified. Set false if the question "
            "anchors the relevant time or the answer is stable. Ignore other kinds of ambiguity.",
}
SCHEMA = dict(type="object", properties={"positive": {"type": "boolean"}},
              required=["positive"], additionalProperties=False)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def sources(folder, fetch=False):
    for name, (url, digest) in FILES.items():
        path = folder / name
        if fetch and not path.exists():
            folder.mkdir(parents=True, exist_ok=True)
            data = urlopen(url, timeout=60).read()
            if sha(data) != digest:
                raise ValueError(name)
            path.write_bytes(data)
        if sha(path.read_bytes()) != digest:
            raise ValueError(name)


def records(folder, task):
    if task == "temp":
        for i, row in enumerate(json.loads((folder / "temp.json").read_text())):
            yield str(i), row["question"], int(row["is_ambiguous"])
    else:
        for split in ("train", "dev"):
            with (folder / (split + ".tsv")).open() as f:
                for row in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE):
                    yield split + "-" + row["topic_id"], row["initial_request"], int(row["clarification_need"])


def heuristic(task, text):
    s = text.lower()
    if task == "clariq":
        s = re.sub(r"^(tell me about|find me information about|i'm looking for|show me|information on) ", "", s)
        return len(s.split()) <= 3 or bool(re.search(r"\b(information about|something|anything|stuff|things)\b", s))
    return not re.search(r"\b(?:18|19|20)\d\d\b", s) and bool(re.search(
        r"\b(is|are|has|have|does|do|most|latest|last|current|now|today|highest|largest|best|oldest)\b", s))


def sample(folder, task):
    items, conflicts = {}, set()
    for source, text, label in records(folder, task):
        key = " ".join(text.casefold().split())
        if items.setdefault(key, (source, text, label))[2] != label:
            conflicts.add(key)
    levels = (1, 2, 3, 4) if task == "clariq" else (0, 1)
    n = 100 // len(levels)
    result = []
    for level in levels:
        keys = [k for k, v in items.items() if k and k not in conflicts and v[2] == level]
        keys.sort(key=lambda k: sha(f"42|{task}|{k}".encode()))
        if len(keys) < n:
            raise ValueError("Insufficient unique items")
        for key in keys[:n]:
            source, question, label = items[key]
            result.append(dict(id=source, text=question, label=label, rule=heuristic(task, question)))
    random.Random(42).shuffle(result)
    if len({r["id"] for r in result}) != 100:
        raise ValueError("Duplicate IDs")
    return result


def jobs(items, task):
    return [dict(id=r["id"], prompt=TASKS[task] + "\nQuestion: " + r["text"], contract="decision") for r in items]


def config(cfg, task):
    return {k: cfg[k] for k in ("model", "digest", "options", "ollama", "think") if k in cfg} | dict(
        task=task, schemas={"decision": SCHEMA}, sources={k: v[1] for k, v in FILES.items()})


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--folder", type=Path, default=RUNS)
    parser.add_argument("--fetch", action="store_true")
    args = parser.parse_args()
    sources(args.folder, args.fetch)
    for task in TASKS:
        inputs = jobs(sample(args.folder, task), task)
        for model, cfg in t.configs().items():
            print(task, model, flush=True)
            t.study.run(args.folder / f"{task}-{model}.jsonl", inputs, config(cfg, task))
