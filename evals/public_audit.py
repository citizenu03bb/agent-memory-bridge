"""Exploratory second annotation, separate from the original pilot."""
import argparse
import json

from . import public_questions as p
from . import public_report as r
from .properties_report import compact

ARCHIVE = p.ROOT / "public_audit.json"
MODELS = ("qwen3.5:4b", "gemma4-12b-text:latest")
GUIDE = """Review a standalone forum excerpt without its thread. Identify the events being timed.
Return grounded=false if the action or reference is missing (e.g. unexplained 'this'), more than
one time measure is requested, or the text asks for advice rather than reporting a measure.
Implicit events are fine if the action is identifiable. Do not invent missing context.
Label one run from start to finish duration, recurring starts interval, lateness versus a
schedule delay, storage until deletion retention, otherwise unknown. A numeric value is unnecessary.
Excerpt: """
SCHEMA = dict(type="object", properties={"grounded": {"type": "boolean"},
              "category": p.SCHEMA["properties"]["category"]},
              required=["grounded", "category"], additionalProperties=False)


def vote(raw):
    try:
        obj = json.loads(raw)
    except ValueError:
        return None
    if (not isinstance(obj, dict) or set(obj) != {"grounded", "category"}
            or type(obj["grounded"]) is not bool or obj["category"] not in p.CATEGORIES):
        return None
    return obj["grounded"] and obj["category"] != "unknown"


def run():
    configs = p.t.configs()
    installed = {m["name"]: m["digest"] for m in p.t.study.p.local("tags")["models"]}
    lines = (p.PRIVATE / "questions").read_text().splitlines()
    questions = dict(zip(r.IDS, lines, strict=True))
    jobs = [dict(id=j["id"], prompt=GUIDE + questions[j["id"]], contract="audit")
            for j in p.inputs(lines, True)]
    results = {}
    for model in MODELS:
        cfg = dict(model=model, digest=installed[model], options=configs["Qwen"]["options"],
                   ollama=configs["Qwen"]["ollama"], schemas={"audit": SCHEMA}, think=False)
        path = p.PRIVATE / (model.split(":")[0] + "-audit.jsonl")
        p.t.study.run(path, jobs, cfg)
        rows = compact(path, jobs)["rows"]
        answers = {x["id"]: vote(x["response"]) for x in rows}
        if set(answers) != set(r.IDS) or len(rows) != len(r.IDS):
            raise ValueError("Incomplete audit")
        results[model] = dict(settings=cfg, answers=answers)
        print(model, len(rows), flush=True)
    with ARCHIVE.open("x") as f:
        json.dump(results, f, indent=2)
        f.write("\n")


def report(data, decisions):
    r.validate(decisions)
    votes = [data[k]["answers"] for k in MODELS]
    if any(set(v) != set(r.IDS) or any(x is not None and type(x) is not bool for x in v.values())
           for v in votes):
        raise ValueError("Invalid annotation archive")
    common = r.consensus(*votes)
    print("# Exploratory context audit · automatic labels only\n")
    print("C is Qwen 3.5 4B and D is Gemma 4 12B text. These annotators share model families with the gates. "
          "None in the consensus means no agreed label. This second check was added after the initial reference failed to distinguish ambiguous cases.\n")
    rows = []
    for lang in ("fr", "en"):
        for name, reference in (("agreement", common), ("C", votes[0]), ("D", votes[1])):
            for model in ("Qwen", "Gemma"):
                answers = {k: v["answer"] for k, v in decisions[model]["rows"].items()}
                rows.append([lang, name, model, *r.score(reference, answers, lang)])
    r.table("Lang Reference Model N Specific Pass Ambiguous Reject Correct Balanced-%", rows)
    r.table("ID C D Consensus", [[k, votes[0][k], votes[1][k], common[k]] for k in r.IDS])
    print("These labels do not establish human agreement.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--collect", action="store_true")
    if parser.parse_args().collect:
        run()
    else:
        report(json.loads(ARCHIVE.read_text()), json.loads(p.ARCHIVE.read_text()))
