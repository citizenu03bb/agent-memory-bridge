"""Subject and measurement sentence IDs versus copied evidence."""
import argparse
import json
from pathlib import Path
import random

from . import entities as prior
from . import entities_report as baseline

m = prior.m
ARCHIVE = m.p.ROOT / "links.json"
DEFAULT = m.p.ROOT / "runs" / "links.jsonl"
SUBJECTS = {
    "en": ("The first", "The second", "One of the two"),
    "fr": ("Le premier", "Le second", "L’un des deux"),
}
IDS = {
    "en": ("List each measured fact separately. Copy its entity, number as a string, property and original "
           "unit. Do not convert. In subject_id give the sentence ID naming the measured subject. "
           "In measurement_id give the distinct sentence ID containing the measurement."),
    "fr": ("Liste séparément chaque fait mesuré. Copie son entité, son nombre en chaîne, sa propriété et son "
           "unité d’origine. Ne convertis pas. Dans subject_id indique l’ID de la phrase qui nomme le sujet "
           "mesuré. Dans measurement_id indique l’ID distinct de la phrase contenant la mesure."),
}
SPAN = {
    "en": " In quote copy the exact passage from the sentence naming the subject through the measurement sentence.",
    "fr": " Dans quote copie le passage exact de la phrase nommant le sujet jusqu’à celle de la mesure.",
}


def cases():
    for c in prior.cases():
        if c["mode"] != "reference":
            continue
        lang = c["lang"]
        intros, measures = zip(*(chunk.split(". ") for chunk in c["chunks"]))
        intros = [s + "." for s in intros]
        yield dict(c, lines=[intros[0], measures[0], intros[1], measures[1]], links=[(1, 2), (3, 4)])
        predicates = [s.split(" ", 1)[1] for s in measures]
        order = [0, 1] if c["topic"] in ("01", "02") else [1, 0]
        lines = intros + [SUBJECTS[lang][i] + " " + predicates[i] for i in order]
        yield dict(c, mode="ordinal", lines=lines, passage=" ".join(lines),
                   links=[(1, 3 + order.index(0)), (2, 3 + order.index(1))])
        if c["side"] == "positive":
            i = int(c["main"] in intros[1])
            lines = intros + [SUBJECTS[lang][2] + " " + predicates[i]]
            yield dict(c, mode="ambiguous", side="unknown", lines=lines, passage=" ".join(lines), links=[])


def key(c):
    return "-".join((c["topic"], c["lang"], c["mode"], c["side"]))


def jobs():
    items = []
    for c in cases():
        lang = c["lang"]
        end = prior.RULE[lang] + m.split.INSTRUCTIONS[lang]["end"] + ", ".join(sorted(m.p.labels(lang).values()))
        for arm in ("copy", "ids"):
            if arm == "copy":
                if c["mode"] == "reference":
                    continue
                prompt = m.TEXT[lang][1].split(" and the exact" if lang == "en" else " et la phrase")[0]
                prompt += (". Do not convert." if lang == "en" else ". Ne convertis pas.") + SPAN[lang]
                text = c["passage"]
            else:
                prompt = IDS[lang]
                text = "\n".join(f"[{i}] {s}" for i, s in enumerate(c["lines"], 1))
            contract = f"{lang}-{arm}-{len(c['lines'])}"
            items.append(dict(id=key(c)+"-"+arm, contract=contract, prompt=prompt+end+".\nPassage: "+text))
    random.Random(42).shuffle(items)
    return items


def schema(lang, arm, n):
    result = m.schema(lang, "passage")
    if arm == "ids":
        item = result["properties"]["facts"]["items"]
        fields = item["properties"]
        del fields["quote"]
        for field in ("subject_id", "measurement_id"):
            fields[field] = dict(type="integer", enum=list(range(1, n+1)))
        item["required"] = list(fields)
    return result


def config():
    baseline.validated(json.loads(prior.ARCHIVE.read_text()))
    return {**prior.config(), "prior": m.p.e2c.sha(prior.ARCHIVE),
            "schemas": {f"{lang}-{arm}-{n}": schema(lang, arm, n)
                        for lang in m.TEXT for arm in ("copy", "ids") for n in (3, 4)}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=DEFAULT)
    if m.config(m.p.settings()) != json.loads(m.ARCHIVE.read_text())["settings"]:
        raise ValueError("Local model or options differ")
    m.p.run_jobs(parser.parse_args().output, jobs(), config())
