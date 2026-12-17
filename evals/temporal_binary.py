"""One independent binary decision per bilingual temporal question."""
import argparse
from pathlib import Path
import random

from . import temporal_rule as rule
from . import temporal_rule_report as prior

DEFAULT = rule.p.ROOT / "runs" / "temporal_binary.jsonl"
SCHEMA = {"type": "object", "properties": {"identifiable": {"type": "boolean"}},
          "required": ["identifiable"], "additionalProperties": False}
TASK = {
    "en": "Does the question identify exactly one of these time measures? "
          "Set identifiable to true if the events are clear, even implicitly. "
          "Set it to false if several measures fit or only a topic and unit are given. "
          "No numerical answer is needed.\n",
    "fr": "La question désigne-t-elle une seule de ces mesures temporelles ? "
          "Mets identifiable à true si les événements sont clairs, même implicitement. "
          "Mets identifiable à false si plusieurs mesures conviennent ou si seuls un sujet et une unité sont donnés. "
          "Aucune réponse chiffrée n’est nécessaire.\n",
}


def jobs():
    items = []
    for case in rule.cases():
        lang = case["lang"]
        definitions = rule.g.GLOSSARY[lang].split("\n", 1)[1]
        prompt = definitions + TASK[lang] + "Question: " + case["question"]
        items.append(dict(id=case["id"], prompt=prompt, contract="binary"))
    random.Random(42).shuffle(items)
    return items


def config(cfg):
    return {**cfg, "schemas": {"binary": SCHEMA}, "rule_archive": rule.p.e2c.sha(prior.ARCHIVE)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=DEFAULT)
    cfg = rule.config(rule.g.config(rule.g.t.config(rule.p.settings())))
    rule.p.run_jobs(parser.parse_args().output, jobs(), config(cfg))
