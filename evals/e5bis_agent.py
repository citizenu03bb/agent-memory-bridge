"""Run independent, read-only Codex CLI sessions on public fixtures."""
import argparse
import json
import os
import random
import re
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from . import e5bis as p
from .properties_report import compact
from .retrieve import cli, populate

FLAGS = ["exec", "--ephemeral", "--ignore-user-config", "--skip-git-repo-check",
         "--sandbox", "read-only", "-c", 'model_reasoning_effort="low"', "--json"]
RULE = """Decide the historical question from the supplied memory snapshot. Use only current evidence.
Cite the smallest sufficient set of current neutral IDs supporting every part of your answer.
If more evidence is needed, use only cat on the local files search.txt (topic search) or nXX.txt
(full read for neutral:nXX). Multiple files per cat allowed. No other tools or files.
Return only JSON {"answer":"A","sources":["neutral:n00"]} with your chosen option A, B, C or unknown.
"""


def verify_index(data):
    jobs, cfg = p.jobs(), data["settings"]
    if data["jobs"] != jobs or data["fingerprint"] != p.e5.signature(jobs, cfg):
        raise ValueError("Changed index inputs")
    if len(data["rows"]) != len(jobs) or cfg["digest"] != p.e5.settings()["digest"]:
        raise ValueError("Incomplete index or wrong model")
    topics = {}
    for job, row in zip(jobs, data["rows"], strict=True):
        if job["id"] != row["id"] or row["stop"] != "stop":
            raise ValueError("Unexpected call")
        topics[row["id"]] = json.loads(row["response"])["topic"]
        if topics[row["id"]] not in p.TOPICS:
            raise ValueError("Unknown topic")
    return topics


def incremental(data):
    topics = verify_index(data)
    cache = {}
    def sync(items):
        changed = 0
        for key in items:
            text = p.load("")[key]["text"]
            if key not in cache or cache[key][0] != text:
                cache[key] = (text, topics[key])
                changed += 1
        return changed
    ids = list(p.load(""))
    if [sync(ids[:-1]), sync(ids), sync(ids)] != [15, 1, 0]:
        raise ValueError("Unexpected index refresh")
    return {**{k: v[1] for k, v in cache.items()}, **{k: topics[k] for k in p.load("_tasks")}}


def select(raw, topics, key):
    data = json.loads(raw)
    hits = {e["id"] for e in data["entries"] if topics[e["id"].split(":")[1]] == topics[key]}
    if not hits or topics[key] == "other":
        return raw
    keep, other = [], []
    for i, e in enumerate(data["entries"]):
        if i < 2 or e["id"] in hits or e["status"] != "active" or e.get("pinned"):
            keep.append(e)
        else:
            other.append(e["id"])
    if not other:
        return raw
    return p.e5.compact(dict(data, entries=keep, other_ids=other))+"\n"


def routes(index):
    topics = incremental(index)
    notes = {k: (r["text"], {"scope":"project:demo"}) for k, r in p.load("").items()}
    jobs = {}
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        store = root/"neutral"
        populate(store, dict(notes=notes, links=[("n03", "n12", "supersedes")]), "C")
        env = dict(HOME=tmp, XDG_DATA_HOME=tmp, AMB_NEUTRAL_DIR=str(store),
                   AMB_CODEX_DIR=str(root/"codex"), AMB_CLAUDE_PROJECTS_DIR=str(root/"claude"))
        with patch.dict(os.environ, env, clear=True):
            reads = {k+".txt": cli("read", "neutral:"+k) for k in notes}
            for key, row in p.load("_tasks").items():
                search = cli("search", row["anchor"])
                ids = list(dict.fromkeys(re.findall(r"^neutral:(n\d+):\d+:", search, re.M)))
                a = search + "".join("\nread neutral:"+i+"\n"+reads[i+".txt"] for i in ids)
                b = cli("brief", "--task", row["task"], "--project", "demo", "--budget", "1500", "--format", "json")
                for arm, payload in zip("ABC", [a, b, select(b, topics, key)]):
                    prompt = RULE + row["task"]+"\n"+row["options"]+"\nMemory:\n"+payload
                    jobs[key+"-"+arm] = dict(prompt=prompt, files={**reads, "search.txt": search}, payload=payload)
    return jobs


def schedule(jobs):
    order = list(jobs)
    random.Random(42).shuffle(order)
    return order


def invoke(job):
    with TemporaryDirectory() as tmp:
        for name, body in job["files"].items():
            (Path(tmp)/name).write_text(body)
        return subprocess.run(["codex", *FLAGS, "-"], cwd=tmp, text=True, input=job["prompt"],
                              capture_output=True, timeout=180)


def run(limit, index_path):
    p.RUN.mkdir(parents=True, exist_ok=True)
    index = json.loads(index_path.read_text())
    jobs = routes(index)
    log = p.RUN / "agent.jsonl"
    done = [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []
    version = subprocess.check_output(["codex", "--version"], text=True).strip()
    for i, key in enumerate(schedule(jobs)):
        info = dict(key=key, version=version, fingerprint=p.e5.signature([jobs[key]], FLAGS))
        if i < len(done):
            if any(done[i][k] != v for k, v in info.items()):
                raise ValueError("Changed run")
            continue
        if i >= limit:
            break
        res, seconds = p.e5.timed(lambda: invoke(jobs[key]))
        path = p.RUN / (key+".log")
        path.write_text(res.stdout+"\n"+res.stderr)
        events = [json.loads(line) for line in res.stdout.splitlines() if line.startswith("{")]
        if res.returncode or not events or events[-1]["type"] != "turn.completed":
            raise RuntimeError(f"Unfinished call, see {path}")
        items = [e["item"] for e in events if e["type"] == "item.completed"]
        answers = [r["text"] for r in items if r["type"] == "agent_message"]
        commands = [r["command"] for r in items if r["type"] == "command_execution"]
        row = dict(**info, usage=events[-1]["usage"], seconds=seconds,
                   response=answers[-1] if answers else "", commands=commands)
        p.e5.append(log, row)
        print(key, row["usage"], len(commands), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=12)
    parser.add_argument("--index", type=Path, default=p.INDEX)
    args = parser.parse_args()
    if not args.index.exists():
        data = compact(p.RUN / "index.jsonl", p.jobs())
        verify_index(data)
        with args.index.open("x") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
            f.write("\n")
    run(args.limit, args.index)
