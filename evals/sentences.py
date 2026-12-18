"""Same prompts and schema for one or two sentences."""
import argparse
import csv
import json
from pathlib import Path
import random
import re

from . import multifact as m
from . import preindex_report as previous

DATA = m.p.ROOT / "sentences.tsv"
ARCHIVE = m.p.ROOT / "sentences.json"
DEFAULT = m.p.ROOT / "runs" / "sentences.jsonl"
ENTITIES = {"05": ("Vega", "Orion"), "06": ("Lyra", "Draco")}


def cases():
    yield from m.cases()
    with DATA.open(encoding="utf-8") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            for lang in m.TEXT:
                for side in ("positive", "negative"):
                    yield dict(topic=row["id"], lang=lang, side=side, question=row[lang+"_question"],
                               passage=row[lang+"_"+side], value=row["value"], asked=row["asked"],
                               other=row["other"], unit=row["unit"])


def split(text):
    parts = re.split(r"(?<=\.) ", text)
    if len(parts) != 2:
        raise ValueError("Expected two fixture sentences")
    return parts


def jobs():
    prefixes = {}
    for j in m.jobs():
        part = j["contract"].split("-")[1].title() + ": "
        prefixes[j["contract"]] = j["prompt"].split(part)[0] + part
    items = []
    for c in cases():
        key = c["topic"] + "-" + c["lang"] + "-"
        if c["topic"] in ENTITIES:
            if c["side"] == "positive":
                contract = c["lang"] + "-question"
                items.append(dict(id=key+"shared-question", prompt=prefixes[contract]+c["question"], contract=contract))
            parts = [("passage", c["passage"])]
        else:
            parts = []
        parts.extend((str(i), text) for i, text in enumerate(split(c["passage"])))
        for suffix, text in parts:
            contract = c["lang"] + "-passage"
            items.append(dict(id=key+c["side"]+"-"+suffix, prompt=prefixes[contract]+text, contract=contract))
    random.Random(42).shuffle(items)
    return items


def config():
    prior = json.loads(m.ARCHIVE.read_text())
    previous.validated(prior)
    return {**prior["settings"], "extension": m.p.e2c.sha(DATA), "prior": m.p.e2c.sha(m.ARCHIVE)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=DEFAULT)
    cfg = config()
    if m.config(m.p.settings()) != json.loads(m.ARCHIVE.read_text())["settings"]:
        raise ValueError("Local model or options differ")
    m.p.run_jobs(parser.parse_args().output, jobs(), cfg)
