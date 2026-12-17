"""Separate stateless Qwen requests for questions and passages."""
import argparse
from pathlib import Path
import random

from . import properties as p
from .properties_report import ARCHIVE as PRIOR

DATA = p.ROOT / "independent.tsv"
DEFAULT = p.ROOT / "runs" / "independent.jsonl"
FIELDS = {"question": p.KEYS[:2], "passage": (*p.KEYS[2:], "quote")}
INSTRUCTIONS = {
    "en": {
        "question": "Extract the requested property and unit from the question.",
        "passage": "Extract the observed property and unit actually given by the passage. "
                   "Copy the shortest exact phrase containing the observed value and original unit "
                   "into quote. Do not convert the value. For a categorical fact copy the key phrase.",
        "end": " For a categorical fact use none as its unit. Use unknown if unclear.\nProperties: ",
    },
    "fr": {
        "question": "Extrais la propriété et l’unité demandées par la question.",
        "passage": "Extrais la propriété et l’unité observées dans le passage. Copie dans quote "
                   "le plus court extrait exact contenant la valeur observée et son unité d’origine. "
                   "Ne convertis pas la valeur. Pour un fait qualitatif, copie l’expression clé.",
        "end": " Pour un fait qualitatif, indique none comme unité. Si la propriété est indéterminée, "
               "utilise inconnu, et pour une unité indéterminée, unknown.\nPropriétés : ",
    },
}


def schema(lang, part):
    full = p.schema(lang, "structured")
    return {**full, "properties": {k: full["properties"][k] for k in FIELDS[part]},
            "required": list(FIELDS[part])}


def cases():
    yield from p.cases()
    yield from p.cases(DATA)


def jobs():
    items = p.jobs(DATA)
    for c in cases():
        lang = c["lang"]
        msg = INSTRUCTIONS[lang]
        vocab = ", ".join(sorted(p.labels(lang).values()))
        for part in FIELDS:
            if part == "question" and c["side"] == "negative":
                continue
            side = "shared" if part == "question" else c["side"]
            prompt = msg[part] + msg["end"] + vocab + ".\n" + part.title() + ": " + c[part]
            items.append(dict(id="-".join((c["topic"], lang, side, part)),
                              prompt=prompt, contract=lang + "-" + part))
    random.Random(42).shuffle(items)
    return items


def config(cfg):
    schemas = {lang + "-" + part: schema(lang, part) for lang in INSTRUCTIONS for part in FIELDS}
    return {**cfg, "schemas": {**cfg["schemas"], **schemas},
            "challenge": p.e2c.sha(DATA), "prior": p.e2c.sha(PRIOR)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=DEFAULT)
    p.run_jobs(parser.parse_args().output, jobs(), config(p.settings()))
