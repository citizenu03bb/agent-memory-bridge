"""Small independent multi-fact extraction probe."""
import argparse
import csv
from pathlib import Path
import random

from . import independent as split
from . import properties as p

DATA = p.ROOT / "multifact.tsv"
ARCHIVE = p.ROOT / "multifact.json"
DEFAULT = p.ROOT / "runs" / "multifact.jsonl"
TEXT = {
    "en": ("Extract the requested entity, property and unit.",
           "List each measured fact separately. Copy its entity, number as a string, property, original unit "
           "and the exact sentence containing the entity and value as quote. Do not convert."),
    "fr": ("Extrais l’entité, la propriété et l’unité demandées.",
           "Liste séparément chaque fait mesuré. Copie son entité, son nombre en chaîne, sa propriété, son unité "
           "d’origine et la phrase exacte contenant l’entité et la valeur dans quote. Ne convertis pas."),
}


def schema(lang, part):
    fields = split.schema(lang, part)["properties"]
    fields["entity"] = {"type": "string"}
    if part == "passage":
        fields["value"] = {"type": "string"}
        fields = {"facts": dict(type="array", maxItems=4, items=dict(
            type="object", properties=fields, required=list(fields), additionalProperties=False))}
    return dict(type="object", properties=fields, required=list(fields), additionalProperties=False)


def cases():
    with DATA.open(encoding="utf-8") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            for lang in TEXT:
                for side in ("positive", "negative"):
                    yield dict(topic=row["id"], lang=lang, side=side, question=row[lang+"_question"],
                               passage=row[lang+"_"+side], value=row["value"], asked=row["asked"],
                               other=row["other"], unit=row["unit"])


def jobs():
    items = []
    for c in cases():
        lang = c["lang"]
        for i, part in enumerate(("question", "passage")):
            if not i and c["side"] == "negative":
                continue
            key = "-".join((c["topic"], lang, c["side"] if i else "shared", part))
            prompt = TEXT[lang][i] + split.INSTRUCTIONS[lang]["end"] + ", ".join(sorted(p.labels(lang).values()))
            items.append(dict(id=key, prompt=prompt + ".\n" + part.title() + ": " + c[part],
                              contract=lang + "-" + part))
    random.Random(42).shuffle(items)
    return items


def config(cfg):
    return {**cfg, "data": p.e2c.sha(DATA), "options": {**cfg["options"], "num_predict": 256},
            "schemas": {lang+"-"+part: schema(lang, part) for lang in TEXT for part in split.FIELDS}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=DEFAULT)
    p.run_jobs(parser.parse_args().output, jobs(), config(p.settings()))
