"""E5 ter: public handoff fixtures and incremental local classification."""
import csv
import json
import random

from . import e5bis_agent as prior
from .properties_report import compact

p = prior.p
ROOT = p.ROOT
RUN = ROOT / "runs" / "e5ter"
INDEX = ROOT / "e5ter_index.json"
ARCHIVE = ROOT / "e5ter.json"
TASKS = {
    "graph": dict(base="13e7e30379d9c653d0fae8451b21d7fc3350d7da", fix="7cea3f19cbd3339f285ef248a9cf0d91a25e8df8",
                  extra=["n02", "n04", "n13", "n15"], gold=["n17", "n18"],
                  queries=[("replacement", "competing replacement successors disputed graph links"),
                           ("branch", "branch validation cycle brief graph dispute")],
                  files=["graph/critical.py"],
                  task="Resume the graph fix for competing replacements. Edit only graph/critical.py under src/agent_memory_bridge."),
    "scope": dict(base="7cea3f19cbd3339f285ef248a9cf0d91a25e8df8", fix="209a69ab2760ac857a10f5f7b8cd9a806c762e7c",
                  extra=["n02", "n04", "n13", "n15"], gold=["n21", "n22"],
                  queries=[("portée", "portée Codex agrégats globaux graphe brief"),
                           ("validation", "validation rollouts projet domicile brief")],
                  files=["brief.py", "graph/core.py"],
                  task="Reprends la correction de la portée Codex du brief. Modifie seulement brief.py et graph/core.py sous src/agent_memory_bridge."),
}


def notes(task):
    result = {k: p.load("")[k]["text"] for k in TASKS[task]["extra"]}
    with (ROOT / "e5ter.tsv").open(encoding="utf-8") as f:
        result.update({r["id"]: r["text"] for r in csv.DictReader(f, delimiter="\t") if r["task"] == task})
    return result


def jobs():
    previous = {j["id"]: j for j in p.jobs()}
    items = []
    for task, cfg in TASKS.items():
        for key, text in notes(task).items():
            if key not in previous:
                prefix = previous["n01"]["prompt"].rsplit("\n", 1)[0]
                items.append(dict(id=key, prompt=prefix+"\n"+text, contract="topic"))
        for i, (_, query) in enumerate(cfg["queries"]):
            items.append(dict(id=task+str(i), prompt=prefix+"\n"+query, contract="topic"))
    return items


def classify():
    old = json.loads(p.INDEX.read_text())
    prior.verify_index(old)
    cfg = old["settings"]
    if {m["name"]:m["digest"] for m in p.e5.local("tags")["models"]}.get(cfg["model"]) != cfg["digest"]:
        raise ValueError("Unexpected local model")
    path = RUN / "index.jsonl"
    p.run_jobs(path, jobs(), cfg)
    data = compact(path, jobs())
    topics(data)
    with INDEX.open("x") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")


def topics(data):
    old = json.loads(p.INDEX.read_text())
    result = prior.verify_index(old)
    if (data["jobs"] != jobs() or data["settings"] != old["settings"]
            or data["fingerprint"] != p.e5.signature(jobs(), old["settings"])):
        raise ValueError("Changed inputs")
    for j, r in zip(jobs(), data["rows"], strict=True):
        label = json.loads(r["response"])["topic"]
        if j["id"] != r["id"] or label not in p.TOPICS or r["stop"] != "stop":
            raise ValueError("Invalid classification")
        result[r["id"]] = label
    return result


if __name__ == "__main__":
    classify()
