"""Paired entity-copy experiment on renamed and pronoun-linked passages."""
import argparse
import csv
import json
from pathlib import Path
import random

from . import multifact as m

DATA = m.p.ROOT / "entities.tsv"
ARCHIVE = m.p.ROOT / "entities.json"
DEFAULT = m.p.ROOT / "runs" / "entities.jsonl"
RULE = {
    "en": " In entity copy only the exact proper name of the measured subject, preserving case, without articles, verbs, pronouns or punctuation. Omit the fact if the name is ambiguous.",
    "fr": " Dans entity copie uniquement le nom propre exact du sujet mesuré, en respectant la casse, sans article, verbe, pronom ni ponctuation. Omets le fait si le nom est ambigu.",
}
REFERENCE = {
    "en": " For a pronoun, quote both consecutive sentences together, including the antecedent.",
    "fr": " Pour un pronom, cite ensemble les deux phrases consécutives, antécédent inclus.",
}


def cases():
    with DATA.open(encoding="utf-8") as f:
        names = {r["id"]: r for r in csv.DictReader(f, delimiter="\t")}
    for c in m.cases():
        row = names[c["topic"]]
        lang = c["lang"]
        main, other = row["main"], row["other"]
        question = c["question"].replace("d’Atlas", "de Atlas").replace("Atlas", main)
        for mode in ("direct", "reference"):
            chunks = []
            for sentence in c["passage"][:-1].split(". "):
                subject, predicate = sentence.split(" ", 1)
                name = main if subject == "Atlas" else other
                prefix = name if mode == "direct" else row[lang].replace("NAME", name)
                chunks.append(prefix + " " + predicate + ".")
            yield dict(c, mode=mode, main=main, distractor=other, question=question,
                       chunks=chunks, passage=" ".join(chunks))


def jobs():
    items = []
    for c in cases():
        lang = c["lang"]
        key = c["topic"] + "-" + lang + "-"
        end = m.split.INSTRUCTIONS[lang]["end"] + ", ".join(sorted(m.p.labels(lang).values()))
        if c["mode"] == "direct" and c["side"] == "positive":
            items.append(dict(id=key+"question", contract=lang+"-question",
                              prompt=m.TEXT[lang][0]+end+".\nQuestion: "+c["question"]))
        for arm in ("base", "copy"):
            prompt = m.TEXT[lang][1]
            if c["mode"] == "reference":
                prompt += REFERENCE[lang]
            if arm == "copy":
                prompt += RULE[lang]
            items.append(dict(id=key+c["mode"]+"-"+c["side"]+"-"+arm, contract=lang+"-passage",
                              prompt=prompt+end+".\nPassage: "+c["passage"]))
    random.Random(42).shuffle(items)
    return items


def config():
    return {**json.loads(m.ARCHIVE.read_text())["settings"], "entities": m.p.e2c.sha(DATA)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=DEFAULT)
    cfg = config()
    if m.config(m.p.settings()) != json.loads(m.ARCHIVE.read_text())["settings"]:
        raise ValueError("Local model or options differ")
    m.p.run_jobs(parser.parse_args().output, jobs(), cfg)
