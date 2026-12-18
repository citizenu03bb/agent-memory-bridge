"""E5 bis fixtures and isolated local topic classification."""
import csv
import json
from pathlib import Path
import random

from . import e5
from .properties import run_jobs

ROOT = e5.ROOT
RUN = ROOT / "runs" / "e5bis"
INDEX = ROOT / "e5bis_index.json"
ARCHIVE = ROOT / "e5bis.json"
TOPICS = ["installation", "relations", "attempts", "evaluation", "other"]


def load(name):
    with (ROOT / f"e5bis{name}.tsv").open(encoding="utf-8") as f:
        return {r["id"]: r for r in csv.DictReader(f, delimiter="\t")}


def jobs():
    items = []
    for group, field in (("", "text"), ("_tasks", "task")):
        for key, row in load(group).items():
            prompt = ("Classify the primary subject of this English or French text. Choose installation for "
                      "packages and dependencies, relations for graph links or disputes, attempts for failure "
                      "evidence and reproduction, evaluation for benchmark outcomes, other otherwise.\n"+row[field])
            items.append(dict(id=key, prompt=prompt, contract="topic"))
    return items


def local_index(path):
    cfg = e5.settings()
    installed = {m["name"]: m["digest"] for m in e5.local("tags")["models"]}
    if installed.get(cfg["model"]) != cfg["digest"]:
        raise ValueError("Unexpected local model")
    schema = dict(type="object", required=["topic"], additionalProperties=False,
                  properties=dict(topic=dict(type="string", enum=TOPICS)))
    settings = dict(model=cfg["model"], digest=cfg["digest"], options={**e5.OPTIONS, "num_predict": 32},
                    ollama=e5.local("version")["version"], schemas={"topic": schema})
    run_jobs(path, jobs(), settings)


if __name__ == "__main__":
    local_index(RUN / "index.jsonl")
