"""Add an explicit abstention rule to the frozen temporal glossary."""
import argparse
import csv
from pathlib import Path
import random

from . import glossary as g
from . import glossary_report as prior
from . import properties as p

DATA = p.ROOT / "temporal_rule.tsv"
DEFAULT = p.ROOT / "runs" / "temporal_rule.jsonl"
RULE = {
    "en": "Choose a property only if the question identifies both events, explicitly or implicitly. "
          "If multiple measures fit or the events are unclear, set requested_property to unknown. "
          "Do not guess from the topic or unit. Keep the stated unit even when abstaining.\n",
    "fr": "Ne choisis une propriété que si la question identifie les deux événements, explicitement ou implicitement. "
          "Si plusieurs mesures conviennent ou si les événements sont flous, mets inconnu dans requested_property. "
          "Ne déduis rien du seul sujet ou de l’unité. Garde l’unité indiquée même en cas d’abstention.\n",
}


def cases():
    for c in g.cases():
        yield dict(c, cohort="prior")
    with DATA.open(encoding="utf-8") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            for lang in RULE:
                for side in ("clear", "unclear"):
                    yield dict(id=f"fresh-{row['id']}-{lang}-{side}", cohort="fresh", lang=lang,
                               topic=row["id"], prop=row["prop"] if side == "clear" else "unknown",
                               unit=row["unit"], question=row[lang + "_" + side])


def jobs():
    prefixes = {j["contract"]: j["prompt"].split("Question: ")[0]
                for j in g.jobs() if j["id"].endswith("-gloss")}
    items = []
    for c in cases():
        lang = c["lang"]
        contract = lang + "-question"
        for arm in ("gloss", "rule"):
            if arm == "gloss" and c["cohort"] == "prior":
                continue
            extra = RULE[lang] if arm == "rule" else ""
            prompt = prefixes[contract] + extra + "Question: " + c["question"]
            items.append(dict(id=c["id"] + "-" + arm, prompt=prompt, contract=contract))
    random.Random(42).shuffle(items)
    return items


def config(cfg):
    return {**cfg, "glossary": p.e2c.sha(prior.ARCHIVE), "pairs": p.e2c.sha(DATA)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=DEFAULT)
    cfg = config(g.config(g.t.config(p.settings())))
    p.run_jobs(parser.parse_args().output, jobs(), cfg)
