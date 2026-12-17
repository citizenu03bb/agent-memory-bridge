"""Frozen Ministral screening and subsequent bilingual transfer."""
import argparse
import json
from pathlib import Path

from . import binary_models_report as models
from . import properties as p
from . import temporal_binary_report as qwen

MINI = "ministral-3:3b"
DIGEST = "f04aa1c738f64e13c625b82ae92504fc0260fa6723b509ed1ece0fa188179b1d"
SCREEN = p.ROOT / "ministral.json"
RUNS = p.ROOT / "runs"


def screen_config(previous):
    return {**previous["settings"], "model": MINI, "digest": DIGEST,
            "qwen_archive": p.e2c.sha(qwen.ARCHIVE)}


def run(path, jobs, cfg):
    installed = {m["name"]: m["digest"] for m in p.local("tags")["models"]}
    if installed.get(cfg["model"]) != cfg["digest"] or p.local("version")["version"] != cfg["ollama"]:
        raise ValueError("Unexpected local model or Ollama version")
    p.run_jobs(path, jobs, cfg)


def screen(path):
    previous = json.loads(qwen.ARCHIVE.read_text())
    qwen.evaluate(previous)
    run(path, previous["jobs"], screen_config(previous))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=RUNS / "ministral.jsonl")
    screen(parser.parse_args().output)
