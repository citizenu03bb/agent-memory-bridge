"""Automatic detection on successful writes and read-only, scoped brief signals."""
import json
from pathlib import Path

import pytest

from agent_memory_bridge import core, reviews
from agent_memory_bridge.brief import brief
from agent_memory_bridge.cli import main
from agent_memory_bridge.graph import links


OLD = "neutral:gateway-origin"
ARGS = dict(title="Gateway change", content="Gateway port now uses 8443.",
            scope="project:demo", evidence="user:verified change", agent="pi")


@pytest.fixture
def old():
    path = core.get_neutral_notes_dir() / "gateway-origin.md"
    path.write_text(core.serialize_frontmatter(
        {"scope": "project:demo", "date": "2020-01-01", "tags": ["pinned"]}, "Gateway port is 443."))
    return path


def view(project="demo", task="gateway", budget=1500):
    return json.loads(brief(project, task, budget, "json"))


def test_record_to_brief_no_approval(old):
    before = old.read_bytes()
    result = core.record_memory(**ARGS)
    node = "neutral:" + Path(result["file"]).stem
    assert result["reviews"] == {"node": node, "created": 1}
    row, = reviews.list_reviews()
    assert (row["src"], row["dst"], row["agent"]) == (node, OLD, "pi")
    assert not reviews.enqueue_reviews(node, "repeat")
    journal = reviews.reviews_path().read_bytes()
    data = view()
    assert data["pending_reviews"] == 1 and data["review_ids"] == [row["id"]]
    assert {e["id"] for e in data["entries"]} == {OLD, node}
    assert all(e["status"] == "active" for e in data["entries"])
    assert "pending_reviews=1" in brief("demo", "gateway")
    assert "pending_reviews" not in view("foreign")
    assert "pending_reviews" not in view("foreign", "gateway port")
    assert reviews.reviews_path().read_bytes() == journal and old.read_bytes() == before
    assert not links.links_path().exists()


@pytest.mark.parametrize("decision", ["reject", "accept", "edit", "delete"])
def test_only_current_pending_reviews(old, decision):
    core.record_memory(**ARGS)
    row, = reviews.list_reviews()
    if decision == "edit":
        old.write_text(old.read_text().replace("443", "80"))
    elif decision == "delete":
        old.unlink()
    else:
        reviews.decide_review(row["id"], decision, "read both", "tester",
                              evidence=None if decision == "defer" else "file:gateway.conf#1")
    data = view()
    assert "pending_reviews" not in data and "review_ids" not in data
    assert bool(links.active_links()) == (decision == "accept")
    if decision == "accept":
        assert data["entries"][0]["current"] == row["src"]


def test_unrelated_task_and_budget_preserve_selection(old):
    old.write_text(old.read_text().replace("pinned", "network"))
    core.record_memory(**ARGS)
    assert "pending_reviews" not in view(task="astronomy")
    old.write_text(old.read_text().replace("network", "pinned"))
    reviews.enqueue_reviews(OLD, "again")
    full = view()
    assert full["pending_reviews"] == 1
    assert full["entries"][0]["pinned"]
    compact = {k: v for k, v in full.items() if k != "review_ids"}
    budget = len(json.dumps(compact, ensure_ascii=False, separators=(",", ":")).encode()) + 1
    assert view(budget=budget) == compact
    tight = view(budget=budget - 1)
    assert tight["entries"] == full["entries"] and tight["pending_reviews"] == 1
    assert len(brief("demo", "gateway", budget - 1, "json").encode()) <= budget - 1


def test_failed_index_and_attempt_do_not_enqueue(old, monkeypatch):
    existing = set(old.parent.iterdir())
    def fail():
        raise OSError("no index")

    with monkeypatch.context() as m:
        m.setattr(core, "rebuild_neutral_index", fail)
        with pytest.raises(OSError):
            core.record_memory(**ARGS)
    assert set(old.parent.iterdir()) == existing and not reviews.reviews_path().exists()
    monkeypatch.setattr(reviews, "after_record", lambda *_: pytest.fail("unexpected scan"))
    result = core.record_memory(**ARGS, kind="attempt", context="gateway host", swap_test="yes")
    assert "reviews" not in result and not reviews.reviews_path().exists()


def test_busy_queue_does_not_block_record_and_can_retry(old):
    with links._Locked():
        result = core.record_memory(**ARGS)
    assert result["reviews"]["skipped"] == "BlockingIOError"
    assert result["status"] == "success" and Path(result["file"]).exists()
    assert len(reviews.enqueue_reviews(result["reviews"]["node"], "retry")) == 1


def test_cli_corrupt_queue_is_visible_and_nonfatal(old, capsys):
    reviews.reviews_path().write_text("{\n")
    assert main(["record", "--title", ARGS["title"], "--content", ARGS["content"],
                 "--scope", ARGS["scope"], "--evidence", ARGS["evidence"]]) == 0
    output = capsys.readouterr().out
    assert "Recorded memory successfully" in output and "Queue unavailable" in output
    assert "line 1: move that line aside" in output and "Retry" not in output
    assert view()["reviews_unavailable"] and len(view()["entries"]) == 2
    assert "reviews_unavailable=true" in brief("demo", "gateway")
    assert reviews.reviews_path().read_text() == "{\n"


def test_torn_queue_tail_heals_on_next_record(old, capsys):
    reviews.reviews_path().write_text('{"id":"x","sta')
    result = core.record_memory(**ARGS)
    assert result["reviews"]["created"] == 1
    assert links.torn_path(reviews.reviews_path()).read_text() == '{"id":"x","sta\n'
    assert view()["pending_reviews"] == 1


def test_append_in_progress_does_not_hide_signal(old):
    core.record_memory(**ARGS)
    with reviews.reviews_path().open("a") as out:
        out.write('{"id":"partial"')
    data = view()
    assert data["pending_reviews"] == 1 and "reviews_unavailable" not in data


def test_deferred_review_stays_visible(old):
    core.record_memory(**ARGS)
    row, = reviews.list_reviews()
    reviews.decide_review(row["id"], "defer", "awaiting logs", "tester")
    data = view()
    assert data["deferred_reviews"] == 1 and "pending_reviews" not in data
    assert "deferred_reviews=1" in brief("demo", "gateway")
    assert "deferred_reviews" not in view("foreign")
    compact = {k: v for k, v in data.items() if k != "deferred_reviews"}
    budget = len(json.dumps(compact, ensure_ascii=False, separators=(",", ":")).encode()) + 1
    assert view(budget=budget) == compact   # dropped before any entry
    reviews.decide_review(row["id"], "reject", "different hosts", "tester", evidence="user:hosts differ")
    assert "deferred_reviews" not in view() and not links.active_links()


@pytest.mark.asyncio
async def test_mcp_record_cli_brief(old, capsys):
    pytest.importorskip("mcp")
    from agent_memory_bridge.mcp_server import app
    receipt = (await app.call_tool("record_memory", ARGS)).content[0].text
    assert "Queued 1" in receipt and "list_reviews" in receipt
    args = dict(project="demo", task="gateway", format="json")
    response = (await app.call_tool("memory_brief", args)).content[0].text
    assert main(["brief", "--project", "demo", "--task", "gateway", "--format", "json"]) == 0
    assert response == capsys.readouterr().out
    assert json.loads(response)["pending_reviews"] == 1 and not links.active_links()
