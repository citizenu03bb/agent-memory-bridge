"""Neutral attempt lifecycle, evidence boundaries and brief integration."""
import json
from pathlib import Path

import pytest

from agent_memory_bridge.attempts import record_attempt, review_attempt
from agent_memory_bridge.brief import brief
from agent_memory_bridge.cli import main
from agent_memory_bridge.core import (build_catalog, parse_frontmatter, read_memory,
                                      record_memory, search_memories)


@pytest.fixture
def log(tmp_path):
    path = tmp_path / "bench.log"
    path.write_text("first\nsecond\nrefutation\n")
    return f"file:{path}#"


def create(log, **opts):
    args = dict(tried="Enable cache", context="GPU 6GB", outcome="Allocation failed",
                evidence=log + "1", swap_test="yes", scope="project:demo", limits="Batch 4 only")
    return record_attempt(**{**args, **opts})


def ident(result):
    return "neutral:" + Path(result["file"]).stem


def test_swap_gate_and_native_guard(log):
    before = build_catalog()
    draft = create(log, swap_test="unsure")
    assert draft["status"] == "draft" and "__AGENT__" in draft["warnings"][0]
    assert "Allocation failed" in Path(draft["file"]).read_text()
    assert search_memories("Allocation failed").startswith("No matches")
    assert "Allocation failed" not in brief("demo", "cache")
    with pytest.raises(ValueError, match="trivial"):
        create(log, swap_test="no")
    with pytest.raises(ValueError, match="native"):
        create(log, agent="codex")
    assert build_catalog() == before


def test_generic_record_requires_context(log):
    with pytest.raises(ValueError, match="context"):
        record_memory("Tried", "Result", evidence=log+"1", kind="attempt", swap_test="yes")
    result = record_memory("Tried", "Result", evidence=log+"1", kind="attempt",
                           context="CPU", hypothesis="lower latency", swap_test="yes")
    meta, text = parse_frontmatter(read_memory(ident(result)))
    assert meta["maturity"] == "observed" and meta["evidence_check"] == "located"
    assert "lower latency" in text and "Only in the recorded context" in text


def test_evidence_and_duplicate_checks(log):
    for ref in ("broken", log+"4", log+"0"):
        with pytest.raises(ValueError):
            create(log, evidence=ref)
    first = create(log)
    with pytest.raises(ValueError, match="Duplicate attempt"):
        create(log, evidence=log+"L1")
    assert ident(first) in create(log, evidence=log+"2")["warnings"][0]
    for ref in ("user:explicit observation", log.replace("bench", "missing")+"1"):
        res = create(log, evidence=ref)
        assert "Unverified" in res["warnings"][0]
        with pytest.raises(ValueError, match="original evidence"):
            review_attempt(ident(res), "reproduced", log+"2", "same", True)


def test_review_and_invalidation(log):
    node = ident(create(log))
    original = read_memory(node)
    for proof, comparable in [(log+"2", False), (log+"1", True), ("user:unverified", True)]:
        with pytest.raises(ValueError):
            review_attempt(node, "reproduced", proof, "same hardware", comparable)
    assert read_memory(node) == original
    review_attempt(node, "reproduced", log+"2", "same hardware", True)
    assert "attempt:reproduced" in brief("demo", "GPU cache")
    with pytest.raises(ValueError, match="refutation"):
        review_attempt(node, "invalidated", log+"3", "")
    with pytest.raises(ValueError, match="distinct"):
        review_attempt(node, "invalidated", log+"2", "faulty data")
    review_attempt(node, "invalidated", log+"3", "faulty data")
    text = brief("demo", "GPU cache")
    assert "Allocation failed" not in text and "faulty data" in text and log+"3" in text
    data = json.loads(brief("demo", "GPU cache", format="json"))["entries"][0]
    assert data["graph_status"] == "active" and data["maturity"] == "invalidated"
    assert "excerpt" not in data and "status" not in data
    meta, _ = parse_frontmatter(read_memory(node))
    assert meta["reproduced_evidence"] == log+"2" and meta["invalidated_evidence"] == log+"3"
    with pytest.raises(ValueError):
        review_attempt(node, "reproduced", log+"1", "undo", True)


def test_only_neutral_attempts_can_be_reviewed(log):
    for key in ["claude:global/webapp_project", "neutral:../foo",
                "neutral:2026-10-21-antigravity-engineering-invariants"]:
        with pytest.raises(ValueError):
            review_attempt(key, "invalidated", log+"2", "bad data")


def test_context_priority_and_limits(log):
    right = ident(create(log))
    other = ident(create(log, context="GPU 24GB", evidence=log+"2"))
    for number, expected in ((6, right), (24, other)):
        entries = json.loads(brief("demo", f"GPU {number}GB cache", format="json"))["entries"]
        assert entries[0]["id"] == expected
        assert entries[0]["limits"] == "Batch 4 only" and entries[0]["source"].startswith(log)
    assert "Allocation failed" not in brief("other", "GPU cache")


def test_cli_attempt(log, capsys):
    args = ["record-attempt", "--tried", "Cache", "--context", "CPU", "--outcome", "slow",
            "--evidence", log+"1"]
    assert main(args) == 0
    assert "Draft only" in capsys.readouterr().out
    assert main(args + ["--swap-test", "yes"]) == 0
    node = next(k for k in build_catalog() if k.endswith("-cache"))
    assert main(["review-attempt", node, "invalidated", "--reason", "wrong clock",
                 "--evidence", log+"2"]) == 0
    assert "invalidated" in capsys.readouterr().out


@pytest.mark.asyncio
async def test_mcp_attempt(log):
    from agent_memory_bridge.mcp_server import app, ToolError
    args = dict(tried="Cache", context="CPU", outcome="slow", evidence=log+"1")
    draft = await app.call_tool("record_attempt", args)
    assert json.loads(draft.content[0].text)["status"] == "draft"
    res = await app.call_tool("record_attempt", {**args, "swap_test": "yes"})
    node = ident(json.loads(res.content[0].text))
    review = dict(node=node, maturity="reproduced", evidence=log+"2", reason="same CPU")
    with pytest.raises(ToolError):
        await app.call_tool("review_attempt", review)
    result = await app.call_tool("review_attempt", {**review, "comparable": True})
    assert json.loads(result.content[0].text)["maturity"] == "reproduced"


def test_commit_alias_cannot_count_as_reproduction(tmp_path, monkeypatch, log):
    import subprocess
    monkeypatch.chdir(tmp_path)

    def git(*args):
        return subprocess.check_output(["git", "-c", "core.hooksPath=/dev/null", *args], text=True).strip()

    git("init", "--quiet")
    git("-c", "user.name=Test", "-c", "user.email=test@example.invalid",
        "-c", "commit.gpgsign=false", "commit", "--allow-empty", "-m", "fixture")
    full = "commit:" + git("rev-parse", "HEAD")
    result = create(log, evidence=full[:15])
    assert result["evidence"] == full
    with pytest.raises(ValueError, match="distinct"):
        review_attempt(ident(result), "reproduced", full, "same run", True)


def test_disputed_observation_is_not_quoted(log):
    from agent_memory_bridge.graph.links import link
    node = ident(create(log))
    other = "claude:global/webapp_project"
    link(node, other, "conflicting results", relation="contradicts")
    answer = brief("demo", "GPU cache")
    assert node in answer and other in answer and "Allocation failed" not in answer
