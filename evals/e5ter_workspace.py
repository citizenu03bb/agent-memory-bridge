"""Rebuild historical source-only sandboxes and verify the hidden tests."""
import io
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory
from unittest.mock import patch

from . import e5ter as p
from .retrieve import cli, populate

SRC = "src/agent_memory_bridge/"
TESTS = ["tests/"+name+".py" for name in ("conftest", "test_links", "test_brief", "test_graph")]


def git(*args):
    return subprocess.check_output(["git", *args], cwd=p.ROOT.parent)


def materialize(root, task, fixed=False, hidden=False):
    cfg = p.TASKS[task]
    rev = cfg["fix"] if fixed else cfg["base"]
    with tarfile.open(fileobj=io.BytesIO(git("archive", rev, SRC, *TESTS))) as archive:
        for member in archive:
            if member.isfile():
                path = root/member.name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(archive.extractfile(member).read())
    if hidden:
        if task == "graph":
            for name in ("test_links", "test_brief"):
                file = f"tests/{name}.py"
                (root/file).write_bytes(git("show", cfg["fix"]+":"+file))
        else:
            body = git("show", cfg["fix"]+":tests/test_scope_and_evidence.py").decode()
            test = body.split("def test_global_codex_notes_")[1].split("\ndef test_missing_relative")[0]
            imports = body.split("def test_removed_predecessor")[0]
            (root/"tests/test_hidden.py").write_text(imports+"def test_global_codex_notes_"+test)
    script = root/"check"
    script.write_text("#!/bin/sh\nset -eu\nmkdir -p .testhome\nexport HOME=\"$PWD/.testhome\" PYTHONPATH=\"$PWD/src\"\n"
                      + shlex.quote(sys.executable)+" -m pytest -q --tb=short tests\n")
    if not hidden:
        script.write_text(script.read_text().replace("--tb=short", "--tb=short -k 'not test_mcp_matches_cli'"))
    script.chmod(0o700)


def check(root):
    proc = subprocess.run(["./check"], cwd=root, capture_output=True, text=True, timeout=60)
    match = re.search(r"(\d+) passed", proc.stdout)
    if not match:
        raise ValueError((proc.stdout + proc.stderr)[-650:])
    return dict(passed=int(match[1]), failed=re.findall(r"^FAILED (\S+)", proc.stdout, re.M),
                ok=proc.returncode == 0)


def controls():
    result = {}
    for task in p.TASKS:
        for fixed in (False, True):
            with TemporaryDirectory() as tmp:
                root = Path(tmp)
                materialize(root, task, fixed, True)
                stats = check(root)
                if stats["ok"] != fixed or (not fixed and not stats["failed"]):
                    raise ValueError(stats)
                result[task+("-fixed" if fixed else "-parent")] = stats
    return result


def routes(task, labels):
    cfg = p.TASKS[task]
    notes = {k: (text, {"scope":"project:demo"}) for k, text in p.notes(task).items()}
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        store = root/"neutral"
        populate(store, dict(notes=notes, links=[]), "C")
        env = dict(HOME=tmp, XDG_DATA_HOME=tmp, AMB_NEUTRAL_DIR=str(store),
                   AMB_CODEX_DIR=str(root/"codex"), AMB_CLAUDE_PROJECTS_DIR=str(root/"claude"))
        with patch.dict(os.environ, env, clear=True):
            reads = {k+".txt": cli("read", "neutral:"+k) for k in notes}
            results = {a: reads.copy() for a in "ABC"}
            for i, (anchor, query) in enumerate(cfg["queries"]):
                name = ("handoff", "validation")[i]
                search = cli("search", anchor)
                ids = list(dict.fromkeys(re.findall(r"^neutral:(n\d+):\d+:", search, re.M)))
                a = search + "".join("\nread neutral:"+k+"\n"+reads[k+".txt"] for k in ids)
                b = cli("brief", "--task", query, "--project", "demo", "--budget", "1500", "--format", "json")
                c = p.prior.select(b, labels, task+str(i))
                for arm, text in zip("ABC", (a, b, c)):
                    results[arm][name+".txt"] = text
                    results[arm][name+"-search.txt"] = search
            return results


if __name__ == "__main__":
    print(json.dumps(controls()))
