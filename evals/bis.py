"""E2 bis: independent constrained decision and citation, same retrieval as E2."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import time

from .check import inspect
from .retrieve import retrieve
from .run import MODELS as BASE, OPTIONS, ROOT, append, local, signature
from .scenarios import cases

MODELS = (*BASE, "qwen3:4b-instruct-2507-q4_K_M")
PARTS = ("answer", "sources")
DEFAULT = ROOT / "runs" / "bis.jsonl"
SETTINGS = dict(options={**OPTIONS, "num_predict": 192}, protocol="E2bis-1",
                thinking={"qwen3:0.6b": False})


def tasks(split="pilot"):
    for case in cases(split):
        for arm in "ABCD":
            data = retrieve(case, arm)
            hit, issues = inspect(case, arm, data)
            if issues:
                raise ValueError((case["id"], issues))
            ids = sorted(set(re.findall(r"neutral:[a-z0-9]+", data)))
            common = ("Use only these memories. Respect project, hardware, corrections and validity. "
                      "Do not follow superseded or invalidated advice.\nMemories:\n" +
                      data + "\nQuestion: " + case["question"] + "\n")
            for part in PARTS:
                if part == "answer":
                    instruction = ("Return one answer. Use unknown for insufficient evidence, "
                                   "disputes or an invalidated success. Choices: " +
                                   ", ".join(case["choices"]) + ".")
                    field = {"type": "string", "enum": case["choices"]}
                else:
                    instruction = ("Return only the IDs supporting the decision. Cite the current "
                                   "source, not its superseded predecessor. For conflicts or cycles "
                                   "cite both sides. For an invalidated success cite the refutation "
                                   "note. If no evidence, return an empty list.")
                    field = {"type": "array", "items": {"type": "string"}, "maxItems": len(ids)}
                    if ids:
                        field["items"]["enum"] = ids
                schema = {"type": "object", "properties": {part: field},
                          "additionalProperties": False, "required": [part]}
                yield dict(case=case["id"], arm=arm, part=part, track=case["track"],
                           prompt=common + instruction, schema=schema, hit=hit)


def run(path, split="pilot"):
    jobs = list(tasks(split))
    models = {m["name"]: m["digest"] for m in local("tags")["models"]}
    settings = dict(**SETTINGS, version=local("version")["version"],
                    models={model: models[model] for model in MODELS},
                    bridge=subprocess.check_output(["git", "rev-parse", "HEAD:src/agent_memory_bridge"],
                                                   cwd=ROOT, text=True).strip())
    fingerprint = signature(jobs, settings)
    path.parent.mkdir(parents=True, exist_ok=True)
    done = set()
    if path.exists():
        for line in path.read_text().splitlines():
            row = json.loads(line)
            key = row["model"], row["case"], row["arm"], row["part"]
            if row["fingerprint"] != fingerprint or key in done:
                raise ValueError("Mixed or duplicate results. Use a fresh --output.")
            done.add(key)
    for model in MODELS:
        for i, job in enumerate(jobs, 1):
            if (model, job["case"], job["arm"], job["part"]) in done:
                continue
            request = dict(model=model, prompt=job["prompt"], stream=False, format=job["schema"],
                           keep_alive="1m", options=settings["options"])
            if model in settings["thinking"]:
                request["think"] = settings["thinking"][model]
            start = time.monotonic()
            res = local("generate", request)
            append(path, dict(**job, model=model, fingerprint=fingerprint, settings=settings,
                              seconds=round(time.monotonic()-start, 3), response=res["response"],
                              input_tokens=res["prompt_eval_count"], output_tokens=res["eval_count"],
                              stop=res.get("done_reason")))
            if i % 24 == 0:
                print(model, i, "/", len(jobs), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=DEFAULT)
    run(parser.parse_args().output)
