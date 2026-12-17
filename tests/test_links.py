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


def test_legacy_and_invalid_relation():
    links._append(dict(op="link", src=A, dst=B, reason="legacy"))
    assert links.memory_status(A)["relations"][0]["relation"] == "related"
    with pytest.raises(ValueError, match="relation"):
        links.link(B, C, "unsupported", relation="confirms")
    assert links.memory_status(B)["status"] == "active"


def test_replacement_chain_cli_and_reversal(capsys):
    from agent_memory_bridge.cli import main
    from agent_memory_bridge.core import read_memory
    original = read_memory(A)
    for src, dst in [(B, A), (C, B)]:
        assert main(["link", src, dst, "--reason", "correction", "--relation", "supersedes"]) == 0
    capsys.readouterr()
    assert main(["status", A]) == 0
    info = json.loads(capsys.readouterr().out)
    assert (info["status"], info["path"], info["current"]) == ("superseded", [A, B, C], C)
    assert main(["read", "webapp_project"]) == 0
    warning, body = capsys.readouterr().out.split("\n", 1)
    assert "superseded" in warning and C in warning and body.rstrip() == original.rstrip()
    assert read_memory(A) == original
    links.unlink(B, A, "withdrawn")
    assert links.memory_status(A)["status"] == "active"


@pytest.mark.parametrize("src,dst,issue", [(A, B, "cycle"), (C, A, "branch")])
def test_unresolved_replacement(src, dst, issue):
    links.link(B, A, "new", relation="supersedes")
    links.link(src, dst, "also new", relation="supersedes")
    info = links.memory_status(A)
    assert info["status"] == "disputed" and info["current"] is None
    assert issue in info["issues"][0]


def test_missing_replacement_and_recovery():
    links._append(dict(op="link", src="neutral:gone", dst=A, relation="supersedes", reason="removed"))
    info = links.memory_status(A)
    assert info["current"] is None and info["issues"] == [{"missing": ["neutral:gone"]}]
    links.unlink("neutral:gone", A, "removed")
    assert links.memory_status(A)["status"] == "active"


def test_conflict_is_symmetric_version_specific_and_reversible():
    links.link(B, A, "inconsistent", relation="contradicts")
    with pytest.raises(ValueError, match="Already linked"):
        links.link(A, B, "reverse", relation="contradicts")
    for x, y in ((A, B), (B, A)):
        assert links.memory_status(x)["conflicts"] == [[x, y]]
        assert links.memory_status(x)["status"] == "disputed"
    links.link(C, B, "correction", relation="supersedes")
    assert links.memory_status(A)["status"] == links.memory_status(C)["status"] == "active"
    links.unlink(C, B, "reverted")
    links.unlink(A, B, "resolved")
    assert links.list_links() == []


def test_replacement_points_to_disputed_version():
    links.link(B, A, "new", relation="supersedes")
    links.link(B, C, "conflict", relation="contradicts")
    info = links.memory_status(A)
    assert info["status"] == "superseded" and info["conflicts"] == [[B, C]]


def test_missing_conflict_keeps_both_ids_visible():
    links._append(dict(op="link", src=A, dst="neutral:gone", relation="contradicts", reason="conflict"))
    info = links.memory_status(A)
    assert info["status"] == "disputed" and info["current"] is None
    assert info["conflicts"] == [[A, "neutral:gone"]]


def test_competing_replacements_disputed_until_unlinked():
    links.link(B, A, "revision one", relation="supersedes")
    links.link(C, A, "revision two", relation="supersedes")
    for candidate in (B, C):
        status = links.memory_status(candidate)
        assert status["status"] == "disputed" and status["current"] is None
        assert status["issues"] == [{"predecessor": A, "branch": sorted([B, C])}]
    links.unlink(C, A, "withdraw competing claim")
    assert links.memory_status(A)["current"] == B
    assert links.memory_status(B)["status"] == "active"


def test_competition_follows_descendants_without_tainting_unrelated_nodes():
    from agent_memory_bridge.graph.critical import CriticalIndex
    edges = {(new, old): {"relation": "supersedes"} for old, new in
             [("a", "b"), ("a", "c"), ("b", "d"), ("d", "e"), ("e", "d")]}
    idx = CriticalIndex(set("abcdef"), edges)
    for node in "abcde":
        assert idx.resolve(node)["status"] == "disputed"
    assert idx.resolve("f")["status"] == "active"
