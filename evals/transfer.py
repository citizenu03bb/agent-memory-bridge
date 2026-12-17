"""Transfer the frozen binary prompt to new parallel situations."""
import argparse
import csv
import json
from pathlib import Path
import random

from . import binary_transfer as study
from . import ministral_report as screen

DATA = study.p.ROOT / "binary_transfer.tsv"
ARCHIVE = study.p.ROOT / "transfer.json"


def cases():
    with DATA.open(encoding="utf-8") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            for lang in ("en", "fr"):
                for side in ("clear", "unclear"):
                    yield dict(id=f"{row['id']}-{lang}-{side}", lang=lang, topic=row["id"],
                               specific=side == "clear", kind=row["kind"], prop=row["property"],
                               question=row[lang + "_" + side])


def jobs():
    previous = json.loads(study.qwen.ARCHIVE.read_text())
    languages = {c["id"]: c["lang"] for c in study.qwen.pilot.rule.cases()}
    prefixes = {}
    for job in previous["jobs"]:
        lang = languages[job["id"]]
        prefix = job["prompt"].split("Question: ")[0]
        if prefixes.setdefault(lang, prefix) != prefix:
            raise ValueError("Mixed prompts")
    items = [dict(id=c["id"], prompt=prefixes[c["lang"]] + "Question: " + c["question"],
                  contract="binary") for c in cases()]
    random.Random(42).shuffle(items)
    return items


def configs():
    sources = {"Qwen": study.qwen.ARCHIVE, "Gemma": study.models.ARCHIVE, "Ministral": study.SCREEN}
    mini = json.loads(study.SCREEN.read_text())
    if not screen.eligible(screen.evaluate(mini)):
        del sources["Ministral"]
    return {name: {**json.loads(path.read_text())["settings"], "corpus": study.p.e2c.sha(DATA),
                   "source": study.p.e2c.sha(path)} for name, path in sources.items()}


def path_for(root, name):
    return root / ("transfer-" + name.lower() + ".jsonl")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs", type=Path, default=study.RUNS)
    args = parser.parse_args()
    inputs = jobs()
    for model, config in configs().items():
        print(model, flush=True)
        study.run(path_for(args.runs, model), inputs, config)
