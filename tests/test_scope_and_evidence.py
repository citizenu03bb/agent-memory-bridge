"""Regression cases for incomplete catalogs and clients outside the project."""
import json
from pathlib import Path
import subprocess

import pytest

from agent_memory_bridge.attempts import _proof
from agent_memory_bridge.brief import brief
from agent_memory_bridge.config import get_codex_memory_dir, get_neutral_notes_dir
from agent_memory_bridge.graph.core import Graph
from agent_memory_bridge.graph.links import link, memory_status


def test_removed_predecessor_is_history_not_a_missing_successor():
    notes = get_neutral_notes_dir()
    (notes / "old.md").write_text("Historical configuration")
    (notes / "new.md").write_text("Telemetry beacon uses port 8342")
    link("neutral:new", "neutral:old", "new port", relation="supersedes")
    (notes / "old.md").unlink()
    state = memory_status("neutral:new")
    assert state["status"] == "active" and state["current"] == "neutral:new"
    assert state["relations"][0]["dst"] == "neutral:old"
    assert "8342" in brief("demo", "telemetry beacon")


def test_filtered_predecessor_does_not_invalidate_claude_note():
    key = "claude:global/webapp_project"
    link(key, "codex:rollout/webapp_agent_corrections", "new rules", relation="supersedes")
    assert Graph(source="claude").critical.resolve(key)["status"] == "active"


def test_global_codex_notes_are_eligible_only_in_brief():
    directory = get_codex_memory_dir()
    for name in ("MEMORY", "memory_summary", "raw_memories"):
        (directory / f"{name}.md").write_text(f"Telemetry beacon for {name}\ncwd: /other/project\n")
    for name, cwd in [("home", f"cwd: {Path.home()}/."), ("unknown", ""), ("foreign", "cwd: /other/app")]:
        (directory / "rollout_summaries" / f"{name}.md").write_text(f"{cwd}\nTelemetry beacon for {name}")
    entries = json.loads(brief("demo", "telemetry beacon", 3000, "json"))["entries"]
    ids = {e["id"] for e in entries}
    assert ids == {"codex:MEMORY", "codex:memory_summary", "codex:rollout/home"}
    assert not {"codex:MEMORY", "codex:memory_summary"}.intersection(Graph().nodes)


def test_missing_relative_reference_stays_relative(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert _proof("file:src/missing.py#L10") == ("file:src/missing.py#10", None)


@pytest.mark.asyncio
async def test_mcp_resolves_file_and_review_commit_outside_repo(tmp_path, monkeypatch):
    from agent_memory_bridge.mcp_server import app
    project = tmp_path / "work"
    project.mkdir()
    monkeypatch.chdir(tmp_path)
    (project / "run.log").write_text("test data\n")

    def git(*args):
        return subprocess.check_output(["git", "-C", str(project), "-c", "core.hooksPath=/dev/null",
                                        "-c", "commit.gpgsign=false", *args], text=True).strip()

    git("init", "--quiet")
    git("-c", "user.name=Test", "-c", "user.email=test@example.invalid",
        "commit", "--allow-empty", "-m", "rerun")
    sha = git("rev-parse", "HEAD")
    args = dict(tried="cache", context="CPU", outcome="slow", evidence="file:run.log#1",
                project_dir=str(project), swap_test="yes")
    record = json.loads((await app.call_tool("record_attempt", args)).content[0].text)
    assert record["evidence"] == f"file:{project}/run.log#1"
    monkeypatch.setenv("GIT_DIR", str(tmp_path / "irrelevant.git"))
    review = dict(node="neutral:" + Path(record["file"]).stem, maturity="reproduced",
                  evidence="commit:" + sha[:10], comparable=True, reason="same CPU",
                  project_dir=str(project))
    result = json.loads((await app.call_tool("review_attempt", review)).content[0].text)
    assert result["evidence"] == "commit:" + sha
    assert Path.cwd() == tmp_path


def test_invalid_crlf_frontmatter_is_not_silently_accepted():
    (get_neutral_notes_dir() / "broken.md").write_bytes(b"---\r\ntags: [pinned\r\n---\r\ntext")
    with pytest.raises(ValueError, match="pins.*broken"):
        brief("demo", "test")


def test_relative_project_dir_is_rejected():
    with pytest.raises(ValueError, match="absolute directory"):
        _proof("file:src/main.py#1", project_dir="relative")
