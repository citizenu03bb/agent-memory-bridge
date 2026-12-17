"""One Gemma gate call per frozen Qwen prompt."""
import argparse
import json
from pathlib import Path

from . import properties as p
from . import temporal_binary_report as qwen

MODEL = "gemma4:e4b-it-q4_K_M"
DIGEST = "dc35e8d9c6061baa6f0fa870975ab6932e2542b579b13ea0f199fa4bb7300c9c"
DEFAULT = p.ROOT / "runs" / "binary_models.jsonl"


def config(previous, digest):
    if digest != DIGEST:
        raise ValueError("Unexpected Gemma digest")
    return {**previous["settings"], "model": MODEL, "digest": digest, "think": False,
            "qwen_archive": p.e2c.sha(qwen.ARCHIVE)}


def run(path):
    previous = json.loads(qwen.ARCHIVE.read_text())
    qwen.evaluate(previous)
    models = {m["name"]: m["digest"] for m in p.local("tags")["models"]}
    cfg = config(previous, models.get(MODEL, ""))
    if p.local("version")["version"] != cfg["ollama"]:
        raise ValueError("Ollama version differs from baseline")
    p.run_jobs(path, previous["jobs"], cfg)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=DEFAULT)
    run(parser.parse_args().output)
