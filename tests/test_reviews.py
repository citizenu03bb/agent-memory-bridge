"""Persistent R1 review queue with isolated graph and journals."""
from concurrent.futures import ThreadPoolExecutor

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
        out.write('{"id":')
    with pytest.raises(ValueError, match="journal"):
        decide(key)
    assert not links.active_links()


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


def test_truncated_link_cannot_swallow_acceptance(pair):
    key = enqueue()
    links.links_path().write_text('{"op":"link"')
    with pytest.raises(ValueError, match="links journal"):
        decide(key)
    assert links.links_path().read_text() == '{"op":"link"'
    assert links.active_links() == {}  # Legacy graph reader remains tolerant.


def test_changed_detector_cannot_silently_change_decision(pair, monkeypatch):
    key = enqueue()
    monkeypatch.setattr(r, "detect_obsolescence", lambda *_: [])
    with pytest.raises(ValueError, match="suggestion changed"):
        decide(key)
    assert not links.active_links()
