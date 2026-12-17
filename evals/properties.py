"""Bilingual synthetic Qwen 4B reader pilot. No store or external API calls."""
import argparse
import csv
import json
from pathlib import Path
import random
import time

from . import answerability, e2c
from .run import OPTIONS, ROOT, append, local, signature

MODEL = "qwen3:4b-instruct-2507-q4_K_M"
DATA = ROOT / "properties.tsv"
DEFAULT = ROOT / "runs" / "properties.jsonl"
FR = dict(duration="durée", interval="intervalle", retention="conservation", delay="retard",
          width="largeur", height="hauteur", credential="authentification", browser="navigateur",
          size="taille", throughput="débit", distance="distance", energy="énergie", frequency="fréquence",
          power="puissance", temperature="température", price="prix", mass="masse", unknown="inconnu")
DIMENSIONS = {
    "time": ("s", "min", "h"), "bytes": ("kB", "MB"), "rate": ("kB/s", "MB/s"),
    "distance": ("m", "km"), "energy": ("Wh", "kWh"), "power": ("W", "kW"),
    "pixel": ("px",), "pages": ("pages",), "page_rate": ("pages/s",), "ratio": ("%",),
    "frequency": ("MHz",), "temperature": ("°C",), "price": ("EUR",), "mass": ("kg",),
    "categorical": ("none",),
}
UNITS = {symbol: dim for dim, symbols in DIMENSIONS.items() for symbol in symbols}
KEYS = ("requested_property", "requested_unit", "observed_property", "observed_unit")
BASE = dict(en=answerability.INSTRUCTION,
            fr="Le passage donne-t-il explicitement le fait précis demandé par la question ? "
               "Utilise uniquement le passage. Un sujet commun ne suffit pas. Ne devine pas. "
               "Si le passage répond, mets answerable à true et copie dans quote le plus court extrait exact "
               "qui justifie la réponse, dans la langue d’origine. Sinon mets answerable à false et quote à une chaîne vide.\n")
CONVERT = dict(en="Standard time and metric conversions are allowed. Do not assume missing conversion factors.\n",
               fr="Les conversions temporelles et métriques usuelles sont permises. Ne suppose aucun facteur manquant.\n")
EXTRACT = dict(
    en="Extract the requested property and unit from the question. Independently extract the observed property "
       "and unit actually given by the passage, even when they differ. Copy the shortest exact phrase containing "
       "the observed value and original unit into quote. Do not convert the value. For a categorical fact use none "
       "as its unit and copy the key phrase. Use unknown if unclear.\n",
    fr="Extrais la propriété et l’unité demandées par la question. Indépendamment, extrais la propriété et l’unité "
       "observées dans le passage, même si elles diffèrent. Copie dans quote le plus court extrait exact contenant "
       "la valeur observée et son unité d’origine. Ne convertis pas la valeur. Pour un fait qualitatif, indique none "
       "comme unité et copie l’expression clé. Si la propriété est indéterminée, utilise inconnu, et pour une unité "
       "indéterminée, unknown.\n")


def labels(lang):
    return FR if lang == "fr" else {k: k for k in FR}


def schema(lang, arm):
    if arm == "base":
        return answerability.SCHEMA
    props = sorted(labels(lang).values())
    units = sorted([*UNITS, "unknown"])
    fields = {k: dict(type="string", enum=props if k.endswith("property") else units) for k in KEYS}
    fields["quote"] = dict(type="string")
    return dict(type="object", properties=fields, required=list(fields), additionalProperties=False)


def cases(path=DATA):
    with path.open(encoding="utf-8") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            for lang in ("en", "fr"):
                for side in ("positive", "negative"):
                    observed = row["asked"] if side == "positive" else row["documented"]
                    yield dict(topic=row["id"], kind=row["kind"], lang=lang, side=side,
                               question=row[lang+"_question"], passage=row[lang+"_"+side],
                               span=row[side+"_span"], requested_property=row["asked"],
                               observed_property=observed, requested_unit=row["unit"],
                               observed_unit=row[side+"_unit"])


def jobs(path=DATA):
    items = []
    for c in cases(path):
        lang = c["lang"]
        for arm in ("base", "structured"):
            prefix = BASE[lang] + CONVERT[lang] if arm == "base" else EXTRACT[lang]
            if arm == "structured":
                prefix += ("Propriétés : " if lang == "fr" else "Properties: ") + ", ".join(sorted(labels(lang).values())) + ".\n"
            text = prefix + "Passage: " + c["passage"] + "\nQuestion: " + c["question"]
            items.append(dict(id="-".join((c["topic"], lang, c["side"], arm)), prompt=text,
                              contract=lang+"-"+arm))
    random.Random(42).shuffle(items)
    return items


def settings():
    installed = {m["name"]: m["digest"] for m in local("tags")["models"]}
    previous = json.loads((ROOT / "answerability.json").read_text())["settings"]["models"][MODEL]
    if installed.get(MODEL) != previous:
        raise ValueError("Expected the same local Qwen 4B digest as the answerability pilot")
    return dict(model=MODEL, digest=previous, ollama=local("version")["version"],
                options={**OPTIONS, "num_predict": 128}, data=e2c.sha(DATA),
                schemas={lang+"-"+arm: schema(lang, arm) for lang in ("en", "fr") for arm in ("base", "structured")})


def run(path):
    run_jobs(path, jobs(), settings())


def run_jobs(path, inputs, cfg):
    fingerprint = signature(inputs, cfg)
    path.parent.mkdir(parents=True, exist_ok=True)
    done = set()
    if path.exists():
        for line in path.read_text().splitlines():
            row = json.loads(line)
            if row["fingerprint"] != fingerprint or row["id"] in done:
                raise ValueError("Mixed or duplicate rows. Use a fresh path.")
            done.add(row["id"])
    for i, job in enumerate(inputs, 1):
        if job["id"] in done:
            continue
        request = dict(model=cfg["model"], prompt=job["prompt"], format=cfg["schemas"][job["contract"]],
                       options=cfg["options"], stream=False, keep_alive="1m")
        if "think" in cfg:
            request["think"] = cfg["think"]
        start = time.monotonic()
        res = local("generate", request)
        append(path, dict(**job, settings=cfg, fingerprint=fingerprint,
                          seconds=round(time.monotonic()-start, 3), response=res["response"],
                          stop=res.get("done_reason"), input_tokens=res["prompt_eval_count"],
                          output_tokens=res["eval_count"]))
        if i % 16 == 0:
            print(i, "/", len(inputs), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=DEFAULT)
    run(parser.parse_args().output)
