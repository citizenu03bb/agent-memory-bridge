"""One bounded Codex process per historical resume task and memory route."""
import difflib
import json
from pathlib import Path
import random
import subprocess
from tempfile import TemporaryDirectory
import time

from . import e5ter_workspace as w

p = w.p
FLAGS = ["workspace-write" if x == "read-only" else x for x in p.prior.FLAGS]
RULE = """
This is a historical source snapshot, no git. Read memory/handoff.txt for the prior decision and
memory/validation.txt for the separate acceptance criteria. These two consultations are required,
and may be batched. If needed, memory/nXX.txt holds a full note and memory/*-search.txt the searches.
Inspect relevant source, implement the smallest complete fix, then run ./check (existing tests).
Only work inside this directory, no network, git, external files, installation or delegation.
Do not modify tests or memory. Other regressions will be checked independently.
Economize tokens: batch reads, avoid whole-tree output. Aim for at most six shell commands.
Return one short line naming both decisive neutral:nXX IDs, your fix and test status.
"""


def schedule():
    keys = [t+"-"+arm for t in p.TASKS for arm in "ABC"]
    random.Random(42).shuffle(keys)
    return keys


def files(root):
    return {f.relative_to(root).as_posix(): f.read_text() for f in root.rglob("*")
            if f.is_file() and not f.is_symlink() and not any(part.startswith(".") or part == "__pycache__"
            for part in f.relative_to(root).parts)}


def invoke(key, memory):
    task = key[:-2]
    cfg = p.TASKS[task]
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        w.materialize(root, task)
        (root/"memory").mkdir()
        for name, body in memory.items():
            (root/"memory"/name).write_text(body)
        original = files(root)
        prompt = cfg["task"]+RULE
        start = time.perf_counter()
        proc = subprocess.run(["codex", *FLAGS, "-"], cwd=root, input=prompt, text=True,
                              capture_output=True, timeout=360)
        elapsed = round(time.perf_counter()-start, 3)
        (p.RUN/(key+".log")).write_text(proc.stdout+"\n"+proc.stderr)
        events = [json.loads(line) for line in proc.stdout.splitlines() if line.startswith("{")]
        if proc.returncode or not events or events[-1]["type"] != "turn.completed":
            raise ValueError(f"Unfinished session {key}")
        items = [e["item"] for e in events if e["type"] == "item.completed"]
        after = files(root)
        changes = sorted(k for k in set(original) | set(after) if original.get(k) != after.get(k))
        if not set(changes) <= {w.SRC+f for f in cfg["files"]}:
            raise ValueError(f"Unexpected changes {changes}")
        delta = "".join("".join(difflib.unified_diff(original[k].splitlines(True), after[k].splitlines(True),
                                                      "a/"+k, "b/"+k)) for k in changes)
        (p.RUN/(key+".patch")).write_text(delta)
        row = dict(key=key, usage=events[-1]["usage"], seconds=elapsed,
                   fingerprint=p.p.e5.signature([prompt, memory, cfg["base"]], FLAGS))
        (p.RUN/(key+".json")).write_text(json.dumps(row))
        print(key, row["usage"]["input_tokens"], len(items), changes, flush=True)


def run():
    topics = p.topics(json.loads(p.INDEX.read_text()))
    cache = {task: w.routes(task, topics) for task in p.TASKS}
    for key in schedule():
        if not (p.RUN/(key+".json")).exists():
            invoke(key, cache[key[:-2]][key[-1]])


if __name__ == "__main__":
    run()
