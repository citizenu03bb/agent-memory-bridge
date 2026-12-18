"""Reapply reviewed patches only to disposable historical snapshots."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from . import e5ter_agent as agent

p, w = agent.p, agent.w
PATCHES = p.ROOT / "e5ter_patches.json"


def verify(task, delta):
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        w.materialize(root, task, hidden=True)
        before = agent.files(root)
        delta = delta.encode()
        if delta:
            subprocess.run(["git", "apply", "--whitespace=nowarn", "-"], cwd=root,
                           input=delta, check=True)
        after = agent.files(root)
        changed = sorted(k for k in set(before) | set(after) if before.get(k) != after.get(k))
        if not set(changed) <= {w.SRC+f for f in p.TASKS[task]["files"]}:
            raise ValueError("Unexpected patch paths")
        return dict(check=w.check(root), files=changed, sha256=hashlib.sha256(delta).hexdigest())


def verify_all(patches):
    return {key: verify(key[:-2], patches[key]) for key in agent.schedule()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--reviewed-run", action="store_true")
    args = parser.parse_args()
    path = PATCHES
    if args.reviewed_run:
        path = p.RUN / PATCHES.name
        patches = {key: (p.RUN/(key+".patch")).read_text() for key in agent.schedule()}
        with path.open("x") as f:
            json.dump(patches, f, indent=2)
            f.write("\n")
    print(json.dumps(verify_all(json.loads(path.read_text())), indent=2))
