"""Bilingual matched temporal questions, no passage or candidate answer."""
import argparse
from pathlib import Path
import random

from . import independent as split
from . import properties as p

PRIOR = p.ROOT / "independent.json"
DEFAULT = p.ROOT / "runs" / "temporal.jsonl"
PROCESSES = {
    "scan": ("s", "scan", "l’analyse"),
    "export": ("min", "export", "l’export"),
    "backup": ("h", "backup", "la sauvegarde"),
}
STYLES = ("named", "boundary", "natural")
TEMPLATES = {
    "duration": (
        ("What is the duration of one {x} in {u}?",
         "Quelle est la durée de {f} en {u} ?"),
        ("How many {u} elapse from the actual start of the {x} to its completion?",
         "Combien de {u} s’écoulent entre le début effectif de {f} et sa fin ?"),
        ("How long does the {x} itself take in {u}?",
         "En combien de {u} se fait {f} une fois lancée ?"),
    ),
    "interval": (
        ("What is the interval in {u} between consecutive {x} starts?",
         "Quel est l’intervalle en {u} entre deux lancements successifs de {f} ?"),
        ("How many {u} elapse from the start of one {x} to the start of the next?",
         "Combien de {u} séparent le début de {f} du début de la suivante ?"),
        ("Every how many {u} does a new {x} start?",
         "Toutes les combien de {u} relance-t-on {f} ?"),
    ),
    "delay": (
        ("What is the {x} start delay in {u} relative to schedule?",
         "Quel est le retard en {u} du lancement de {f} par rapport à l’horaire prévu ?"),
        ("How many {u} elapse from the scheduled start of the {x} to its later actual start?",
         "Combien de {u} séparent le début prévu de {f} de son début effectif plus tardif ?"),
        ("How many {u} late did the {x} start?",
         "De combien de {u} a-t-on dépassé l’heure prévue pour lancer {f} ?"),
    ),
    "retention": (
        ("What is the retention period for the saved {x} result in {u}?",
         "Quelle est la période de conservation du résultat enregistré de {f} en {u} ?"),
        ("How many {u} elapse between saving the {x} result and deleting it?",
         "Combien de {u} séparent l’enregistrement du résultat de {f} de sa suppression ?"),
        ("How long in {u} do we keep the saved {x} result before removing it?",
         "Pendant combien de {u} garde-t-on le résultat enregistré de {f} avant de l’effacer ?"),
    ),
}


def cases():
    for process, (unit, en, fr) in PROCESSES.items():
        for prop, templates in TEMPLATES.items():
            for style, pair in zip(STYLES, templates, strict=True):
                for lang, template in zip(("en", "fr"), pair, strict=True):
                    question = template.format(x=en, f=fr, u=unit)
                    if process == "export":
                        question = question.replace("lancée", "lancé").replace("de la suivante", "du suivant")
                    yield dict(id="-".join((process, prop, style, lang)), lang=lang, style=style,
                               process=process, prop=prop, unit=unit, question=question)


def jobs():
    items = []
    for c in cases():
        lang = c["lang"]
        msg = split.INSTRUCTIONS[lang]
        vocab = ", ".join(sorted(p.labels(lang).values()))
        prompt = msg["question"] + msg["end"] + vocab + ".\nQuestion: " + c["question"]
        items.append(dict(id=c["id"], prompt=prompt, contract=lang + "-question"))
    random.Random(42).shuffle(items)
    return items


def config(cfg):
    return {**split.config(cfg), "independent": p.e2c.sha(PRIOR)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=DEFAULT)
    p.run_jobs(parser.parse_args().output, jobs(), config(p.settings()))
