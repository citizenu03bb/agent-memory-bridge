"""Links for every agent: links.jsonl, record_memory(links=...), [[full ids]] in all stores."""

import json

import pytest

from agent_memory_bridge.core import record_memory
from agent_memory_bridge.graph import core as gcore
from agent_memory_bridge.graph import links

A = "claude:global/webapp_project"
B = "neutral:2026-10-21-antigravity-engineering-invariants"
C = "codex:rollout/webapp_agent_corrections"


def test_link_requires_reason_and_known_ids():
    with pytest.raises(ValueError, match="reason"):
        links.link(A, B, reason="  ")
    with pytest.raises(ValueError, match="Unknown memory id"):
        links.link(A, "neutral:nope", reason="r")
    with pytest.raises(ValueError, match="itself"):
        links.link(A, A, reason="r")
    assert not links.links_path().exists()


def test_link_unlink_replay():
    links.link(A, B, reason="staging rules apply to the webapp", agent="pi")
    with pytest.raises(ValueError, match="Already linked"):
        links.link(A, B, reason="again")
    assert [(r["src"], r["dst"], r["agent"]) for r in links.list_links()] == [(A, B, "pi")]
    links.unlink(A, B, reason="superseded", agent="pi")
    assert links.list_links() == []
    with pytest.raises(ValueError, match="No such link"):
        links.unlink(A, B, reason="x")
    ops = [json.loads(l)["op"] for l in links.links_path().read_text().splitlines()]
    assert ops == ["link", "unlink"]


def test_alias_ids_are_canonicalised():
    rec = links.link("claude:webapp/rules", A, reason="same project")
    assert rec["src"] == "claude:Projects-webapp/rules"


def test_graph_merges_file_links_and_reports_dead_ones():
    links.link(C, A, reason="codex fixed the webapp")
    g = gcore.Graph()
    assert (C, A) in g.directed
    assert g.link_reasons[(C, A)] == "codex fixed the webapp"
    # the target disappears: reported as dead, never removed from the log
    links._append({"op": "link", "src": A, "dst": "neutral:gone", "reason": "r", "agent": "cli", "ts": "t"})
    g = gcore.Graph()
    assert "neutral:gone" in g.dead_links.get(A, [])
    assert len(links.links_path().read_text().splitlines()) == 2


def test_full_id_wikilinks_are_read_in_every_store(tmp_path):
    res = record_memory(title="Deploy checklist", content=f"Follows [[{A}]].", agent="pi",
                        evidence="user:asked in test")
    nid = "neutral:" + res["filename"][:-3]
    g = gcore.Graph()
    assert (nid, A) in g.directed


def test_record_memory_links_are_validated_and_written():
    with pytest.raises(ValueError, match="Unknown memory id"):
        record_memory(title="Bad", content="x", agent="pi", evidence="user:asked in test", links=["neutral:nope"])
    res = record_memory(title="Good", content="Body.", agent="pi", evidence="user:asked in test",
                        links=[A, "claude:webapp/rules"])
    text = open(res["file"], encoding="utf-8").read()
    assert f"**Related:** [[{A}]] [[claude:Projects-webapp/rules]]" in text
