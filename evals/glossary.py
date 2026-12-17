"""Paired question-only glossary intervention."""
import argparse
import csv
from pathlib import Path
import random

from . import temporal as t
from . import temporal_report as baseline

DATA = t.p.ROOT / "glossary.tsv"
DEFAULT = t.p.ROOT / "runs" / "glossary.jsonl"
GLOSSARY = {
    "en": "Choose the most specific applicable property.\n"
          "duration = actual start to finish of one run.\n"
          "interval = one start to the next start of a recurring event.\n"
          "delay = scheduled start to late actual start.\n"
          "retention = saving data to deleting it.\n",
    "fr": "Choisis la propriété applicable la plus précise.\n"
          "durée = du début effectif à la fin d’une même exécution.\n"
          "intervalle = d’un début au début suivant d’un événement récurrent.\n"
          "retard = du début prévu au début effectif plus tardif.\n"
          "conservation = de l’enregistrement des données à leur suppression.\n",
}


def cases():
    for c in t.cases():
        yield dict(c, group="original")
    with DATA.open(encoding="utf-8") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            for lang in GLOSSARY:
                yield dict(id="new-" + row["id"] + "-" + lang, lang=lang, question=row[lang],
                           prop=row["prop"], unit=row["unit"],
                           group="ambiguous" if row["prop"] == "unknown" else "specific")


def jobs():
    prefixes = {j["contract"]: j["prompt"].split("Question: ")[0] for j in t.jobs()}
    items = []
    for c in cases():
        lang = c["lang"]
        contract = lang + "-question"
        for arm in ("base", "gloss"):
            if arm == "base" and c["group"] == "original":
                continue
            extra = GLOSSARY[lang] if arm == "gloss" else ""
            prompt = prefixes[contract] + extra + "Question: " + c["question"]
            items.append(dict(id=c["id"] + "-" + arm, prompt=prompt, contract=contract))
    random.Random(42).shuffle(items)
    return items


def config(cfg):
    return {**cfg, "temporal": t.p.e2c.sha(baseline.ARCHIVE), "questions": t.p.e2c.sha(DATA)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=DEFAULT)
    cfg = config(t.config(t.p.settings()))
    t.p.run_jobs(parser.parse_args().output, jobs(), cfg)
