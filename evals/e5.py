"""E5: build the three routes and run a bounded local decision agent."""
import argparse
import csv
import json
import os
from pathlib import Path
import random
import re
from tempfile import TemporaryDirectory
import time
from unittest.mock import patch

from . import independent_report as prior
from .preindex import Index, Passage, facts
from .preindex_report import versions
from .retrieve import cli, populate
from .run import ROOT, append, local, signature

DATA = ROOT / "e5.tsv"
ARCHIVE = ROOT / "e5.json"
DEFAULT = ROOT / "runs" / "e5.jsonl"
OPTIONS = dict(num_gpu=0, num_ctx=4096, num_predict=128, seed=42, temperature=0)
RULE = {
    "en": "Decide yes or no using only current evidence. On conflict choose unknown and cite both IDs. "
          "On insufficient evidence choose unknown. Cite only the decisive current source IDs. "
          "Use standard metric conversions. To fetch more evidence choose search or read with source IDs.",
    "fr": "Décide yes ou no selon les seules preuves actuelles. En cas de conflit réponds unknown et cite les deux ID. "
          "Si les preuves manquent réponds unknown. Cite uniquement les ID des sources actuelles décisives. "
          "Conversions métriques usuelles. Pour en savoir plus choisis search ou read avec les ID sources.",
}


def compact(x):
    return json.dumps(x, ensure_ascii=False, separators=(",", ":"))


def materials():
    archive = json.loads(prior.ARCHIVE.read_text())
    calls = prior.validate(archive)
    with DATA.open(encoding="utf-8") as f:
        tasks = list(csv.DictReader(f, delimiter="\t"))
    return archive, calls, tasks


def taskset(lang, tasks):
    rows = [c for c in prior.exp.cases() if c["lang"] == lang]
    keys = [c["topic"]+"-"+lang+"-"+c["side"] for c in rows]
    random.Random(42).shuffle(keys)
    ids = {k: f"m{i:02}" for i, k in enumerate(keys)}
    docs = {ids[k]: k for k in keys}
    bodies = {ids[c["topic"]+"-"+lang+"-"+c["side"]]: c["passage"] for c in rows}
    links, jobs = [], []
    for t in tasks:
        key = t["topic"]+"-"+lang
        src = ids[key+"-positive"]
        gold = ["neutral:"+src]
        if t["relation"] != "-":
            extra = f"m{len(bodies):02}"
            bodies[extra] = t[lang+"_extra"]
            links.append((src, extra, t["relation"]))
            if t["relation"] == "contradicts":
                gold.append("neutral:"+extra)
        query = next(c["question"] for c in rows if c["topic"] == t["topic"])
        jobs.append(dict(id=key, lang=lang, query=query, task=t[lang+"_task"], anchor=t[lang+"_anchor"],
                         gold=sorted(gold), answer=t["answer"]))
    notes = {k: (v, {"scope": "project:demo"}) for k, v in bodies.items()}
    return dict(notes=notes, links=links), docs, jobs


def timed(fn):
    start = time.perf_counter()
    result = fn()
    return result, round(time.perf_counter()-start, 6)


def tools(job):
    search = cli("search", job["anchor"])
    ids = list(dict.fromkeys(re.findall(r"^(neutral:[\w-]+):\d+:", search, re.M)))[:3]
    return search + "".join("\nread " + i + "\n" + cli("read", i) for i in ids)


def shortlist(raw, hits):
    data = json.loads(raw)
    if not any(hits.values()):
        return raw
    keep, other = [], []
    for e in data["entries"]:
        if e.get("pinned") or e["status"] != "active" or hits.get(e["id"]) is None or hits[e["id"]]:
            keep.append(e)
        else:
            other.append(e["id"])
    if not other:
        return raw
    return compact(dict(data, entries=keep, other_ids=other))+"\n"


def routes():
    archive, calls, tasks = materials()
    version = versions(archive)
    costs, result = {}, {}
    for lang in ("en", "fr"):
        case, docs, jobs = taskset(lang, tasks)
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            store = root / "neutral"
            populate(store, case, "C")
            env = dict(HOME=tmp, XDG_DATA_HOME=tmp, AMB_NEUTRAL_DIR=str(store),
                       AMB_CODEX_DIR=str(root/"codex"), AMB_CLAUDE_PROJECTS_DIR=str(root/"claude"))
            sources = {"neutral:"+k: Passage(case["notes"][k][0], lang) for k in docs}
            raw = {sources["neutral:"+k]: calls[v+"-passage"]["response"] for k, v in docs.items()}
            db = Index(root / "cache.db")
            try:
                def sync(visible):
                    return db.refresh(visible, version, lambda p: facts(p, raw[p], False)).result()
                cold = dict(list(sources.items())[:-1])
                for name, visible, expected in (("build", cold, len(cold)), ("insert", sources, 1),
                                                ("warm", sources, 0)):
                    count, seconds = timed(lambda: sync(visible))
                    if count != expected:
                        raise ValueError("Unexpected extraction count")
                    costs[lang+"-"+name] = dict(count=count, seconds=seconds)
                with patch.dict(os.environ, env, clear=True):
                    for job in jobs:
                        a, ta = timed(lambda: tools(job))
                        b, tb = timed(lambda: cli("brief", "--project", "demo", "--task", job["query"],
                                                  "--budget", "900", "--format", "json"))
                        ranked = [e["id"] for e in json.loads(b)["entries"] if e["id"] in sources]
                        q = calls[job["id"]+"-shared-question"]["response"]
                        def select():
                            return shortlist(b, db.annotate(sources, version, ranked, lambda: json.loads(q)))
                        c, tc = timed(select)
                        visible = sorted(set(re.findall(r"neutral:m\d+", a+b+c)))
                        reads, times = {}, {}
                        for key in visible:
                            reads[key], times[key] = timed(lambda: cli("read", key))
                        result[job["id"]] = dict(**job, payload=dict(A=a, B=b, C=c), reads=reads,
                                                 timing=dict(A=ta, B=tb, C=tb+tc, reads=times))
            finally:
                db.close()
    return result, costs


def settings():
    cfg = json.loads(prior.ARCHIVE.read_text())["settings"]
    return dict(model=cfg["model"], digest=cfg["digest"], options=OPTIONS,
                extractor=prior.p.e2c.sha(prior.ARCHIVE), tasks=prior.p.e2c.sha(DATA))


def initial(job, arm):
    return [RULE[job["lang"]], job["query"], job["task"], job["payload"][arm]]


def request(parts, turn):
    ids = sorted(set(re.findall(r"neutral:m\d+", "\n".join(parts))))
    actions = ["yes", "no", "unknown"] + (["search", "read"] if turn < 2 else [])
    schema = dict(type="object", required=["action", "sources"], additionalProperties=False,
                  properties=dict(action=dict(type="string", enum=actions),
                                  sources=dict(type="array", maxItems=3, items=dict(type="string", enum=ids))))
    return "\n".join(parts)+"\nJSON "+"/".join(actions)+"\n", schema


def decision(row, schema):
    try:
        d = json.loads(row["response"])
    except ValueError:
        return None
    props = schema["properties"]
    if (row["stop"] != "stop" or not isinstance(d, dict) or set(d) != set(props)
            or d["action"] not in props["action"]["enum"] or not isinstance(d["sources"], list)
            or len(d["sources"]) > 3 or any(k not in props["sources"]["items"]["enum"] for k in d["sources"])):
        return None
    return d


def follow(job, d):
    if d and d["action"] == "search":
        return job["payload"]["A"], job["timing"]["A"]
    if d and d["action"] == "read":
        ids = d["sources"]
        return ("\n".join(k+"\n"+job["reads"][k] for k in ids) or "No ID",
                sum(job["timing"]["reads"][k] for k in ids))
    return None


def schedule(jobs):
    tasks = [(key, arm) for key in jobs for arm in "ABC"]
    random.Random(42).shuffle(tasks)
    return tasks


def run(path):
    cfg = settings()
    installed = {m["name"]: m["digest"] for m in local("tags")["models"]}
    if installed.get(cfg["model"]) != cfg["digest"]:
        raise ValueError("Unexpected decision model")
    cfg["ollama"] = local("version")["version"]
    path.parent.mkdir(exist_ok=True, parents=True)
    jobs, costs = routes()
    if not path.exists():
        append(path, dict(settings=cfg, jobs=jobs, costs=costs))
    header, *rows = map(json.loads, path.read_text().splitlines())
    check(header, jobs, cfg)
    cursor = 0
    for i, (key, arm) in enumerate(schedule(jobs), 1):
        job = jobs[key]
        parts = initial(job, arm)
        for turn in range(3):
            prompt, schema = request(parts, turn)
            tag = dict(id=key, arm=arm, turn=turn, fingerprint=signature([prompt, schema], cfg))
            if cursor < len(rows):
                row = rows[cursor]
                if any(row[k] != v for k, v in tag.items()):
                    raise ValueError("Mismatched call")
            else:
                result, seconds = timed(lambda: local("generate", dict(model=cfg["model"], prompt=prompt,
                    format=schema, options=OPTIONS, stream=False, keep_alive="2m")))
                row = dict(**tag, response=result["response"], stop=result["done_reason"], seconds=seconds,
                           input_tokens=result["prompt_eval_count"], output_tokens=result["eval_count"])
                append(path, row)
            cursor += 1
            tool = follow(job, decision(row, schema))
            if not tool:
                break
            parts.extend([row["response"], tool[0]])
        if i % 6 == 0:
            print(i, "/", len(jobs)*3, flush=True)
    if cursor < len(rows):
        raise ValueError("Trailing calls")


def check(header, jobs, cfg):
    def stable(items):
        return {k: {p: v for p, v in j.items() if p != "timing"} for k, j in items.items()}
    if header["settings"] != cfg or stable(header["jobs"]) != stable(jobs):
        raise ValueError("Changed inputs or settings")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=DEFAULT)
    run(parser.parse_args().output)
