"""E3c+d local collection with separate labeled and unlabeled samples."""
import argparse
import json
from pathlib import Path
import random
import re
import zipfile

from . import e3

RUNS = e3.RUNS
ARCHIVE = e3.ROOT / "e3cd.json"
ZIP_SHA = "3f5dada69dec05cef1533a64945cd7bafde1aa94b0cdd6fa9a22f881206220db"
PROMPTS = {
    "ambig": "Does this question have multiple plausible interpretations that would give different answers? "
             "Set positive to true if a missing qualifier such as version, event, entity or time makes "
             "multiple distinct answers plausible. Set false for a single interpretation, even with aliases. "
             "Do not answer the question.",
    "en": e3.TASKS["clariq"],
    "fr": "Cette demande de recherche nécessite-t-elle vraiment une question de clarification avant la recherche ? "
          "Mets positive à true si l’intention est assez large ou floue pour qu’une précision change sensiblement "
          "les résultats. Mets false si une recherche ciblée utile est possible telle quelle ou si la précision est mineure.",
}


def norm(s):
    return " ".join(s.casefold().split())


def ambig(folder):
    archive = folder / "ambig.zip"
    if e3.sha(archive.read_bytes()) != ZIP_SHA:
        raise ValueError("Unexpected AmbigNQ archive")
    e3.sources(folder)
    excluded = {norm(r["text"]) for r in e3.sample(folder, "temp")}
    with zipfile.ZipFile(archive) as z:
        records = json.loads(z.read("dev_light.json"))
    pool = {}
    for row in records:
        key = norm(row["question"])
        labels = [a["type"] for a in row["annotations"]]
        if len(labels) < 2 or len(set(labels)) != 1 or key in excluded:
            continue
        label = {"singleAnswer": 0, "multipleQAs": 1}[labels[0]]
        item = pool.setdefault(key, dict(id=str(row["id"]), text=row["question"], label=label,
                                         rule=e3.heuristic("clariq", row["question"])))
        if item["label"] != label:
            excluded.add(key)
    keys = sorted(pool.keys() - excluded, key=lambda k: e3.sha(("42|ambig|" + k).encode()))
    rows = [r for label in (0, 1) for r in [pool[k] for k in keys if pool[k]["label"] == label][:50]]
    random.Random(42).shuffle(rows)
    return rows


def heuristic(lang, text):
    if lang == "en":
        return e3.heuristic("clariq", text)
    s = re.sub(r"^(parle-moi de|trouve-moi des informations sur|je cherche|montre-moi|informations sur) ", "", text.lower())
    return len(s.split()) <= 3 or bool(re.search(r"\b(informations sur|quelque chose|n’importe quoi|trucs|choses)\b", s))


def sample(folder, task):
    if task == "ambig":
        rows = ambig(folder)
    else:
        rows = []
        for lang in ("fr", "en"):
            questions = (folder / f"wild-{lang}.txt").read_text().splitlines()
            if len(questions) != 50:
                raise ValueError("Expected 50 questions")
            rows.extend(dict(id=f"{lang}{i:02}", text=q, rule=heuristic(lang, q))
                        for i, q in enumerate(questions))
        random.Random(42).shuffle(rows)
    if len({r["id"] for r in rows}) != 100 or len({norm(r["text"]) for r in rows}) != 100:
        raise ValueError("Invalid sample")
    return rows


def jobs(rows, task):
    return [dict(id=r["id"], prompt=PROMPTS["ambig" if task == "ambig" else r["id"][:2]]
                 + "\nQuestion: " + r["text"], contract="decision") for r in rows]


def config(cfg, task):
    return {**e3.config(cfg, task), "sources": {"ambig.zip": ZIP_SHA, "temp.json": e3.FILES["temp.json"][1]}
            if task == "ambig" else {"dataset": "allenai/WildChat-1M"}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("task", choices=("ambig", "wild"))
    parser.add_argument("--folder", type=Path, default=RUNS)
    args = parser.parse_args()
    inputs = jobs(sample(args.folder, args.task), args.task)
    for model, cfg in e3.t.configs().items():
        print(model, flush=True)
        e3.t.study.run(args.folder / f"{args.task}-{model}.jsonl", inputs, config(cfg, args.task))
