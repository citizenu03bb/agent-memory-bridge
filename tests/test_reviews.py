"""Persistent R1 review queue with isolated graph and journals."""
from concurrent.futures import ThreadPoolExecutor
import json

import pytest

from agent_memory_bridge import reviews as r
from agent_memory_bridge.core import get_neutral_notes_dir, serialize_frontmatter
from agent_memory_bridge.graph import links

A, B, C = "neutral:old", "neutral:new", "neutral:third"


def note(key, body, day):
    path = get_neutral_notes_dir() / (key.split(":")[1] + ".md")
    path.write_text(serialize_frontmatter({"date": "2026-03-" + day, "scope": "project:test"}, body))
    return path


@pytest.fixture
def pair():
    return note(A, "Gateway port is 80.", "01"), note(B, "Gateway port now uses 443.", "02")


def enqueue():
    proposal, = r.enqueue_reviews(B, "scanner")
    return proposal["id"]


def decide(key, decision="accept", **kwargs):
    if decision != "defer":
        kwargs.setdefault("evidence", "cmd:grep port gateway.conf -> 8443")
    return r.decide_review(key, decision, "  Checked   sources ", " Pat ", **kwargs)


def test_persistent_dedup_without_graph_changes(pair):
    old = [p.read_bytes() for p in pair]
    key = enqueue()
    assert r.enqueue_reviews(B, "again") == r.enqueue_reviews(A, "other") == []
    row, = r.list_reviews()
    assert (row["id"], row["src"], row["dst"], row["kind"]) == (key, B, A, "likely_supersedes")
    assert "change_cue" in row["reasons"]
    assert row["history"][0]["agent"] == "scanner"
    assert "Gateway" not in r.reviews_path().read_text()
    assert not links.links_path().exists()
    assert links.memory_status(A)["status"] == "active"
    assert old == [p.read_bytes() for p in pair]


def test_defer_reject_then_edit(pair):
    key = enqueue()
    decide(key, "defer")
    assert not r.list_reviews() and not r.enqueue_reviews(B, "again")
    assert r.list_reviews("deferred")[0]["id"] == key
    decide(key, "reject")
    assert not r.enqueue_reviews(B, "again")
    row, = r.list_reviews("rejected")
    assert [e["status"] for e in row["history"]] == ["pending", "deferred", "rejected"]
    assert row["history"][-1]["reason"] == "Checked sources"
    with pytest.raises(ValueError, match="closed"):
        decide(key)
    note(A, "Gateway port is 8080.", "01")
    assert enqueue() != key
    assert len(r.list_reviews(None)) == 2
    assert not links.links_path().exists()


def test_accept_is_one_auditable_link_even_after_unlink(pair):
    key = enqueue()
    before = r.reviews_path().read_bytes()
    event = decide(key)
    assert event["review_id"] == key and event["agent"] == "pat"
    assert event["relation"] == "supersedes" and links.memory_status(A)["current"] == B
    assert r.reviews_path().read_bytes() == before
    assert r.list_reviews("accepted")[0]["history"][-1] == event
    links.unlink(B, A, "undo")
    assert links.memory_status(A)["status"] == "active"
    assert not r.enqueue_reviews(B, "again")
    assert r.list_reviews("accepted")[0]["id"] == key


@pytest.mark.parametrize("change", ["edit", "remove", "conflict", "replace"])
def test_stale_review_never_writes(pair, change):
    key = enqueue()
    if change == "edit":
        note(B, "Gateway port now uses 8000.", "02")
    elif change == "remove":
        pair[0].unlink()
    else:
        note(C, "Manual decision", "03")
        links.link(C, A, "independent", relation="contradicts" if change == "conflict" else "supersedes")
    before = links.active_links()
    assert not r.list_reviews() and r.list_reviews("stale")[0]["id"] == key
    with pytest.raises(ValueError, match="Stale"):
        decide(key)
    assert links.active_links() == before


def test_conflict_acceptance(pair):
    note(B, "Gateway port now uses 443.", "01")
    key = enqueue()
    assert decide(key)["relation"] == "contradicts"
    assert links.memory_status(B)["status"] == links.memory_status(A)["status"] == "disputed"


def test_context_requires_explicit_resolution(pair):
    note(B, "Gateway port might now use 443.", "02")
    key = enqueue()
    for kwargs in ({}, {"relation": "supersedes"}, {"relation": "supersedes", "replacement": C},
                   {"relation": "related"}, {"relation": "contradicts", "replacement": A}):
        with pytest.raises(ValueError):
            decide(key, **kwargs)
    assert not links.active_links()
    decide(key, relation="supersedes", replacement=A)
    assert links.memory_status(B)["current"] == A


def test_multiple_candidates_are_independent(pair):
    note(C, "Gateway port is 8888.", "01")
    one, two = r.enqueue_reviews(B, "scan")
    decide(one["id"])
    decide(two["id"])
    assert len(r.list_reviews("accepted")) == 2
    assert all(links.memory_status(k)["current"] == B for k in (A, C))


def test_existing_related_link_not_overwritten(pair):
    links.link(B, A, "prior")
    key = enqueue()
    with pytest.raises(ValueError, match="Already linked"):
        decide(key)
    assert links.list_links()[0]["relation"] == "related"
    assert r.list_reviews()[0]["id"] == key


def test_invalid_input_and_damaged_log(pair):
    with pytest.raises(ValueError):
        r.enqueue_reviews(A, " ")
    key = enqueue()
    for decision, reason, agent in [("accept", "", "a"), ("reject", "r", " "), ("other", "r", "a")]:
        with pytest.raises(ValueError):
            r.decide_review(key, decision, reason, agent)
    with pytest.raises(ValueError):
        decide(key, "reject", relation="contradicts")
    with r.reviews_path().open("a") as out:
        out.write('{"id":\n')
    with pytest.raises(r.JournalError, match="line 2: move that line aside to reviews.jsonl.torn"):
        decide(key)
    with pytest.raises(r.JournalError):
        r.enqueue_reviews(B, "again")
    assert not links.active_links()


def test_torn_review_tail_is_set_aside(pair):
    key = enqueue()
    committed = r.reviews_path().read_text()
    with r.reviews_path().open("a") as out:
        out.write('{"id":"' + key + '","status":"rej')   # crash mid-append
    assert r.list_reviews()[0]["id"] == key          # never acknowledged: ignored
    decide(key, "defer")
    lines = r.reviews_path().read_text().splitlines()
    assert r.reviews_path().read_text().startswith(committed) and len(lines) == 2
    assert links.torn_path(r.reviews_path()).read_text() == '{"id":"' + key + '","status":"rej\n'
    assert r.list_reviews("deferred")[0]["id"] == key


def test_failed_link_write_keeps_review_open(pair, monkeypatch):
    key = enqueue()

    def fail(*args, **kwargs):
        raise OSError("disk full")

    monkeypatch.setattr(links, "_append", fail)
    with pytest.raises(OSError):
        decide(key)
    assert r.list_reviews()[0]["id"] == key
    assert not links.active_links()


def test_concurrent_scan_and_decision(pair):
    def attempt(key):
        try:
            return decide(key)["status"]
        except ValueError as exc:
            assert "closed" in str(exc)
            return "closed"

    with ThreadPoolExecutor(max_workers=2) as pool:
        batches = list(pool.map(lambda k: r.enqueue_reviews(k, "scan"), (A, B)))
        assert sum(map(len, batches)) == 1
        key = r.list_reviews()[0]["id"]
        assert sorted(pool.map(attempt, (key, key))) == ["accepted", "closed"]
    assert len(links.list_links()) == 1


def test_torn_link_tail_is_set_aside_not_counted(pair):
    key = enqueue()
    links.links_path().write_text('{"op":"link"')   # unacknowledged, unterminated
    assert r.list_reviews()[0]["id"] == key and links.active_links() == {}
    assert decide(key)["status"] == "accepted"
    assert links.torn_path(links.links_path()).read_text() == '{"op":"link"\n'
    assert [l["review_id"] for l in links.list_links()] == [key]
    assert r.list_reviews("accepted")[0]["id"] == key


def test_damaged_link_line_is_skipped_like_the_graph(pair):
    key = enqueue()
    links.links_path().write_text('not json\n{"op":"link"}\n')
    assert r.list_reviews()[0]["id"] == key and links.active_links() == {}
    decide(key)
    assert r.list_reviews("accepted")[0]["id"] == key
    assert len(links.active_links()) == 1


def test_changed_detector_cannot_silently_change_decision(pair, monkeypatch):
    key = enqueue()
    monkeypatch.setattr(r, "detect_obsolescence", lambda *_: [])
    with pytest.raises(ValueError, match="suggestion changed"):
        decide(key)
    assert not links.active_links()


def cli(capsys, *args):
    from agent_memory_bridge.cli import main
    assert main(["review", *args]) == 0
    captured = capsys.readouterr()
    assert not captured.err
    return json.loads(captured.out)


def test_cli_lifecycle(pair, capsys):
    receipt = cli(capsys, "scan", B, "--agent", "reader")
    assert receipt["created"] == 1 and not receipt["truncated"]
    key = receipt["items"][0]["id"]
    assert cli(capsys, "scan", A)["created"] == 0
    assert cli(capsys, "list", "--node", A)["items"][0]["id"] == key
    assert cli(capsys, "list", "--node", C)["total"] == 0
    cli(capsys, "defer", key, "--reason", "Vérifier")
    assert cli(capsys, "list")["total"] == 0
    assert cli(capsys, "list", "--status", "deferred")["total"] == 1
    from agent_memory_bridge.cli import main
    assert main(["review", "reject", key, "--reason", "Separate contexts"]) == 1
    assert "needs evidence" in capsys.readouterr().err
    cli(capsys, "reject", key, "--reason", "Separate contexts", "--evidence", "file:regions.md#3")
    row = cli(capsys, "show", key)
    assert row["status"] == "rejected" and row["history"][1]["reason"] == "Vérifier"
    assert row["agent"] == "reader" and row["history"][-1]["agent"] == "cli"
    assert row["history"][-1]["evidence"] == "file:regions.md#3"
    assert not links.active_links()


def test_cli_pagination_and_bounded_receipt(pair, capsys):
    for i in range(10):
        note(f"neutral:extra{i}", f"Gateway port is {90+i}.", "01")
    receipt = cli(capsys, "scan", B)
    assert receipt["created"] == 11 and receipt["truncated"] and len(receipt["items"]) == 10
    page = cli(capsys, "list")
    assert page["total"] == 11 and page["next_offset"] == 10
    assert all("history" not in item and "reasons" in item for item in page["items"])
    last = cli(capsys, "list", "--offset", "10", "--limit", "1")
    assert last["next_offset"] is None and len(last["items"]) == 1
    assert len({x["id"] for x in page["items"] + last["items"]}) == 11


def test_cli_errors_and_ambiguous_direction(pair, capsys):
    from agent_memory_bridge.cli import main
    note(B, "Gateway port might now use 443.", "02")
    key = enqueue()
    for args in (["list", "--limit", "101"], ["list", "--offset", "-1"], ["scan", C],
                 ["show", "bad"], ["accept", key, "--reason", "check"],
                 ["reject", key, "--reason", " "]):
        assert main(["review", *args]) == 1
        captured = capsys.readouterr()
        assert captured.err.startswith("Error:") and not captured.out
    with pytest.raises(SystemExit) as exc:
        main(["review", "accept", key])
    assert exc.value.code == 2
    capsys.readouterr()
    assert not links.active_links()
    event = cli(capsys, "accept", key, "--reason", "Old value verified",
                "--relation", "supersedes", "--replacement", A, "--evidence", "user:443 was rolled back")
    assert event["src"] == A and event["dst"] == B and event["review_id"] == key


@pytest.mark.asyncio
async def test_mcp_cli_interop(pair, capsys):
    pytest.importorskip("mcp")
    from agent_memory_bridge.mcp_server import app, ToolError

    async def call(name, **kwargs):
        return json.loads((await app.call_tool(name, kwargs)).content[0].text)

    assert {"enqueue_reviews", "list_reviews", "get_review", "decide_review"} <= {
        t.name for t in await app.list_tools()}
    receipt = await call("enqueue_reviews", node=B, agent="pi")
    key = receipt["items"][0]["id"]
    assert await call("list_reviews", node=A) == cli(capsys, "list")
    args = dict(review_id=key, agent="claude", reason="Needs verification")
    await call("decide_review", **args, decision="defer")
    assert not links.active_links()
    assert await call("get_review", review_id=key) == cli(capsys, "show", key)
    args["reason"] = "Verified port change"
    with pytest.raises(ToolError, match="needs evidence"):
        await call("decide_review", **args, decision="accept")
    args["evidence"] = "cmd:grep port gateway.conf -> 8443"
    event = await call("decide_review", **args, decision="accept")
    assert event["relation"] == "supersedes" and links.memory_status(A)["current"] == B
    assert event["evidence"] == "cmd:grep port gateway.conf -> 8443"
    assert cli(capsys, "list", "--status", "accepted")["items"][0]["id"] == key
    with pytest.raises(ToolError, match="closed"):
        await call("decide_review", **args, decision="reject")


@pytest.mark.asyncio
async def test_mcp_stale_and_errors(pair):
    pytest.importorskip("mcp")
    from agent_memory_bridge.mcp_server import app, ToolError

    key = enqueue()
    pair[0].unlink()
    for name, args in [("list_reviews", {"limit": 0}), ("get_review", {"review_id": "bad"}),
                       ("enqueue_reviews", {"node": A, "agent": "pi"}),
                       ("decide_review", dict(review_id=key, decision="accept", agent="pi", reason="old"))]:
        with pytest.raises(ToolError):
            await app.call_tool(name, args)
    result = await app.call_tool("list_reviews", {"status": "stale", "node": A})
    assert json.loads(result.content[0].text)["items"][0]["id"] == key
    assert not links.active_links()


@pytest.mark.parametrize("evidence,error", [
    (None, "needs evidence"), ("   ", "needs evidence"), ("looked at it", "Unrecognized"),
    ("cmd:gh repo view", "what it showed"), ("cmd: -> PRIVATE", "what it showed"),
    ("file:conf.yaml", "Unrecognized")])
def test_accept_and_reject_require_checkable_evidence(pair, evidence, error):
    key = enqueue()
    for decision in ("accept", "reject"):
        with pytest.raises(ValueError, match=error):
            r.decide_review(key, decision, "checked", "pi", evidence=evidence)
    assert r.list_reviews()[0]["id"] == key and not links.active_links()
    assert r.decide_review(key, "defer", "awaiting logs", "pi")["status"] == "deferred"
