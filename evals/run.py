"""E2. Local Ollama, one request at a time, synthetic prompts only."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time
import urllib.request

from .check import inspect
from .retrieve import prompt, retrieve
from .scenarios import cases

MODELS = ("gemma3:270m", "qwen3:0.6b")
OPTIONS = dict(num_gpu=0, num_ctx=1024, num_predict=80, seed=42, temperature=0)
ROOT = Path(__file__).resolve().parent
DEFAULT = ROOT / "runs" / "pilot.jsonl"


def local(path, data=None):
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    body = json.dumps(data).encode() if data else None
    with opener.open("http://127.0.0.1:11434/api/" + path, body, timeout=120) as res:
        return json.load(res)


def requests():
    for case in cases("pilot"):
        for arm in "ABCD":
            payload = retrieve(case, arm)
            hit, issues = inspect(case, arm, payload)
            if issues:
                raise ValueError((case["id"], issues))
            yield dict(case=case["id"], track=case["track"], arm=arm, hit=hit,
                       prompt=prompt(case, payload), payload_bytes=len(payload.encode()))


def append(path, row):
    with path.open("a", encoding="utf-8") as f:
        print(json.dumps(row, ensure_ascii=False), file=f, flush=True)
        os.fsync(f.fileno())


def signature(jobs, settings):
    return hashlib.sha256(json.dumps([jobs, settings], sort_keys=True).encode()).hexdigest()


def run(path):
    jobs = list(requests())
    models = {m["name"]: m["digest"] for m in local("tags")["models"]}
    settings = dict(version=local("version")["version"], options=OPTIONS,
                    models={model: models[model] for model in MODELS},
                    bridge=subprocess.check_output(["git", "rev-parse", "HEAD:src/agent_memory_bridge"],
                                                   cwd=ROOT, text=True).strip())
    fingerprint = signature(jobs, settings)
    path.parent.mkdir(parents=True, exist_ok=True)
    done = set()
    if path.exists():
        for line in path.read_text().splitlines():
            r = json.loads(line)
            if r["fingerprint"] != fingerprint:
                raise ValueError("Inputs changed. Use a fresh --output.")
            done.add((r["model"], r["case"], r["arm"]))
    for model in MODELS:
        for i, job in enumerate(jobs, 1):
            if (model, job["case"], job["arm"]) in done:
                continue
            request = dict(model=model, prompt=job["prompt"], stream=False, format="json",
                           keep_alive="1m", options=OPTIONS)
            if model.startswith("qwen3:"):
                request["think"] = False
            start = time.monotonic()
            res = local("generate", request)
            row = dict(**job, model=model, fingerprint=fingerprint, settings=settings,
                       seconds=round(time.monotonic()-start, 3), response=res["response"],
                       input_tokens=res["prompt_eval_count"], output_tokens=res["eval_count"],
                       stop=res.get("done_reason"))
            append(path, row)
            if i % 12 == 0:
                print(model, i, "/", len(jobs), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=DEFAULT)
    run(parser.parse_args().output)
