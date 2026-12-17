"""In-process CLI, including its argument parsing and real serialization."""
import io
import json
import os
import re
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from agent_memory_bridge.cli import main
from .scenarios import populate


def cli(*args):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(list(args))
    if code:
        raise RuntimeError(err.getvalue())
    return out.getvalue()


def retrieve(case, arm):
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        store = root / "neutral"
        populate(store, case, arm)
        env = dict(HOME=tmp, XDG_DATA_HOME=tmp, AMB_NEUTRAL_DIR=str(store),
                   AMB_CODEX_DIR=str(root / "codex"), AMB_CLAUDE_PROJECTS_DIR=str(root / "claude"))
        with patch.dict(os.environ, env, clear=True):
            if arm in "CD":
                return cli("brief", "--project", "demo", "--task", case["query"],
                           "--budget", "900", "--format", "json")
            search = cli("search", case["query"])
            ids = list(dict.fromkeys(re.findall(r"^(neutral:[\w-]+):\d+:", search, re.M)))[:2]
            # Do not expose search snippets twice. B follows one resolved current ID per hit.
            rows = {}
            for key in ids:
                text = cli("read", key)
                rows[key] = text
                if arm == "B" and text.startswith("[memory-status] "):
                    state = json.loads(text.splitlines()[0].split(" ", 1)[1])
                    if state["current"] and state["current"] not in rows:
                        rows[state["current"]] = cli("read", state["current"])
            return json.dumps(rows, separators=(",", ":"))


def prompt(case, payload):
    return ("Use the memory data below. Respect replacements, scope and hardware. "
            "Choose unknown on unresolved conflict, invalidated success or insufficient evidence. "
            "Return JSON with answer (one of " + ", ".join(case["choices"]) +
            ") and sources (array of relevant neutral: IDs, both sides for conflicts).\n"
            + payload + "\n" + case["question"])
