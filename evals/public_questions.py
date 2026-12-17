"""Private local collection. Export only validated structured answers."""
import argparse
import json
from pathlib import Path
import random

from . import transfer as t

ROOT = t.study.p.ROOT
PRIVATE = ROOT / "runs" / "public16"
ARCHIVE = ROOT / "public_decisions.json"
ANNOTATORS = ("ministral-3:3b", "gemma3:1b")
CATEGORIES = ("duration", "interval", "delay", "retention", "unknown")
SCHEMA = dict(type="object", properties={"category": dict(type="string", enum=list(CATEGORIES))},
              required=["category"], additionalProperties=False)
GUIDE = {
    "fr": "Annote cette question isolée. Choisis duration pour le temps d’une opération, interval pour "
          "la récurrence, delay pour le retard par rapport à une heure prévue, retention pour le temps "
          "avant effacement de données. Choisis unknown si plusieurs mesures sont possibles, si aucune "
          "ne convient ou si le contexte manque pour identifier la mesure. Aucun chiffre n’est requis.",
    "en": "Label this isolated question. Choose duration for time taken by one operation, interval for "
          "recurrence, delay for lateness against a schedule, retention for time until data deletion. "
          "Choose unknown if several measures fit, none fit or context is missing to identify the measure. "
          "No number is required.",
}


def inputs(lines, annotate):
    if len(set(lines)) != 16 or len(lines) != 16 or not all(s.strip() for s in lines):
        raise ValueError("Expected 16 distinct questions")
    prefixes = {job["id"].split("-")[1]: job["prompt"].split("Question: ")[0] for job in t.jobs()}
    items = []
    for i, line in enumerate(lines):
        lang = "fr" if i < 8 else "en"
        prefix = GUIDE[lang] + "\n" if annotate else prefixes[lang]
        items.append(dict(id=f"{lang}{i % 8 + 1:02}", prompt=prefix + "Question: " + line,
                          contract="category" if annotate else "binary"))
    random.Random(42).shuffle(items)
    return items


def decode(raw, annotate):
    try:
        if not annotate:
            return t.study.qwen.decode(raw)
        obj = json.loads(raw)
        if isinstance(obj, dict) and set(obj) == {"category"} and obj["category"] in CATEGORIES:
            return obj["category"]
    except ValueError:
        pass
    return None


def collect(folder, output):
    from .properties_report import compact
    lines = (folder / "questions").read_text().splitlines()
    configs = t.configs()
    installed = {m["name"]: m["digest"] for m in t.study.p.local("tags")["models"]}
    annotators = {name: dict(model=name, digest=installed[name], options=configs["Qwen"]["options"],
                             ollama=configs["Qwen"]["ollama"], schemas={"category": SCHEMA})
                  for name in ANNOTATORS}
    result = {}
    for name, cfg in {**annotators, **configs}.items():
        annotate = name in ANNOTATORS
        jobs = inputs(lines, annotate)
        path = folder / (name.replace(":", "_") + ".jsonl")
        t.study.run(path, jobs, cfg)
        run = compact(path, jobs)
        rows = {}
        for r in run["rows"]:
            rows[r["id"]] = dict(answer=decode(r["response"], annotate),
                                 **{k: r[k] for k in ("input_tokens", "output_tokens", "seconds")})
        if len(rows) != len(jobs) or len(run["rows"]) != len(jobs):
            raise ValueError("Incomplete run")
        result[name] = dict(settings=cfg, rows=rows)
        print(name, len(rows), flush=True)
    with output.open("x") as f:
        json.dump(result, f, indent=2)
        f.write("\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--folder", type=Path, default=PRIVATE)
    parser.add_argument("--output", type=Path, default=ARCHIVE)
    args = parser.parse_args()
    collect(args.folder, args.output)
