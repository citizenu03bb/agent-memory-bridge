"""One constrained association choice per detected measurement."""
import argparse
import json
from pathlib import Path
import random
import re

from . import links
from . import links_report as previous

m = links.m
ARCHIVE = m.p.ROOT / "candidates.json"
DEFAULT = m.p.ROOT / "runs" / "candidates.jsonl"
TEXT = {
    "en": ("For each measurement M, choose the one listed subject supported by the passage. "
           "Select NONE (no association) if unclear or unsupported. Classify the measured property.",
           "Properties"),
    "fr": ("Pour chaque mesure M, choisis le seul sujet proposé établi par le passage. "
           "Choisis NONE (aucune association) si le lien est ambigu ou non établi. Classe la propriété mesurée.",
           "Propriétés"),
}


def candidates(lines):
    names, slots = {}, {}
    for i, line in enumerate(lines, 1):
        intro = re.search(r"(?:is called|s’appelle) (\w+)\.$", line)
        measure = re.search(r"\b(\d+) (min|px|h|Wh|W)\b", line)
        if intro:
            name = intro[1]
            if name in names or name == "NONE":
                raise ValueError("Non-unique name")
            names[name] = i
        elif measure and names:
            slots[f"M{i}"] = (i, measure[1], measure[2], dict(names))
        else:
            raise ValueError("Outside fixture grammar")
    return slots


def build(lines, lang):
    instruction, label = TEXT[lang]
    props = sorted(m.p.labels(lang).values())
    prompt = [instruction, label + ": " + ", ".join(props), "Passage:"]
    fields = {}
    slots = candidates(lines)
    for i, line in enumerate(lines, 1):
        key = f"M{i}"
        if key not in slots:
            prompt.append(line)
            continue
        choices = sorted(slots[key][3]) + ["NONE"]
        prompt.append(f"[{key}] {line} ({', '.join(choices)})")
        fields[key] = dict(type="object", required=["subject", "property"], additionalProperties=False,
                           properties={"subject": dict(type="string", enum=choices),
                                       "property": dict(type="string", enum=props)})
    return "\n".join(prompt), dict(type="object", properties=fields, required=list(fields), additionalProperties=False)


def jobs():
    items = []
    for c in links.cases():
        key = links.key(c)
        prompt, _ = build(c["lines"], c["lang"])
        items.append(dict(id=key+"-select", contract=key, prompt=prompt))
    random.Random(42).shuffle(items)
    return items


def config():
    previous.validated(json.loads(links.ARCHIVE.read_text()))
    schemas = {links.key(c): build(c["lines"], c["lang"])[1] for c in links.cases()}
    return {**links.prior.config(), "prior": m.p.e2c.sha(links.ARCHIVE), "schemas": schemas}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=DEFAULT)
    if m.config(m.p.settings()) != json.loads(m.ARCHIVE.read_text())["settings"]:
        raise ValueError("Local model or options differ")
    m.p.run_jobs(parser.parse_args().output, jobs(), config())
