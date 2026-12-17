"""Memory graph over the federated store (hermetic: fake stores from conftest)."""

import json
import os
import re
from pathlib import Path

import pytest

from agent_memory_bridge.graph import check, core, migrate


def _global_mem():
    from agent_memory_bridge.config import get_claude_memory_dir
    return get_claude_memory_dir()


@pytest.fixture
def no_llm(monkeypatch):
    """Fail the test if anything tries to reach a model."""
    import subprocess
    import urllib.request

    def boom(*a, **k):
        raise AssertionError("unexpected model call")

    monkeypatch.setattr(urllib.request, "urlopen", boom)
    monkeypatch.setattr(subprocess, "run", boom)


def test_every_note_has_its_catalog_id():
    g = core.Graph()
    assert "claude:global/webapp_project" in g.nodes
    assert "claude:Projects-webapp/rules" in g.nodes
    assert "codex:rollout/webapp_agent_corrections" in g.nodes
    assert "neutral:2026-10-21-antigravity-engineering-invariants" in g.nodes
    # aggregates and short aliases are not separate notes
    assert "codex:memory_summary" not in g.nodes
    assert "claude:webapp/rules" not in g.nodes
    assert not any(":" not in k for k in g.nodes)


def test_short_links_resolve_in_scope_then_global():
    (_global_mem() / "a_note.md").write_text("See [[npm_global_prefix]].\n")
    sub = _global_mem().parent.parent / (_global_mem().parent.name + "-Projects-webapp") / "memory"
    (sub / "deploy.md").write_text("Rules: [[rules]]; prefix: [[npm_global_prefix]].\n")
    g = core.Graph()
    assert ("claude:global/a_note", "claude:global/npm_global_prefix") in g.directed
    assert ("claude:Projects-webapp/deploy", "claude:Projects-webapp/rules") in g.directed
    assert ("claude:Projects-webapp/deploy", "claude:global/npm_global_prefix") in g.directed


def test_links_in_code_are_ignored_and_dead_links_reported():
    (_global_mem() / "doc.md").write_text("Edges are `[[wikilinks]]`. Also [[no_such_note]].\n")
    g = core.Graph()
    assert g.dead_links.get("claude:global/doc") == ["no_such_note"]


def test_build_without_config_makes_no_model_call(no_llm, tmp_path):
    from agent_memory_bridge.graph import build
    out = tmp_path / "g.html"
    st = build.build(out=str(out), quiet=True)
    assert st["spark"] is None
    assert core.spark_models() == []
    html = out.read_text()
    assert "__DATA__" not in html and "__TITLE__" not in html
    data = json.loads(re.search(r'<script id="data" type="application/json">(.*?)</script>', html, re.S).group(1))
    assert data["legacy_ids"]["webapp_project"] == "claude:global/webapp_project"


def test_check_reports_orphan_with_suggestions():
    (_global_mem() / "gpu_notes.md").write_text("Webapp staging GPU RTX 3060 deployed.\n")
    rep = check.check(str(_global_mem() / "gpu_notes.md"))
    assert rep["id"] == "claude:global/gpu_notes"
    assert rep["orphan"] is True
    assert any(s["id"] == "claude:global/webapp_project" for s in rep["suggestions"])
    assert "ORPHAN" in check.as_text(rep)


def test_claude_hook_adapter_is_silent_off_memory():
    assert check.claude_hook(json.dumps({"tool_input": {"file_path": "/etc/hosts"}})) == ""
    assert check.claude_hook("not json") == ""
    ev = {"tool_input": {"file_path": str(_global_mem() / "webapp_project.md")}}
    out = check.claude_hook(json.dumps(ev))
    assert out == "" or json.loads(out)["hookSpecificOutput"]["hookEventName"] == "PostToolUse"


def test_is_memory_path():
    assert check.is_memory_path(str(_global_mem() / "webapp_project.md"))
    assert not check.is_memory_path(str(_global_mem() / "MEMORY.md"))
    assert not check.is_memory_path("/tmp/x.md")


def test_migrate_rewrites_short_ids_idempotently(capsys):
    sd = Path(core.state_dir())
    sd.mkdir(parents=True)
    spark = {"a": "webapp_project", "b": "neutral:x", "title": "T", "sig": "neutral:x|webapp_project|T"}
    (sd / "saved_sparks.json").write_text(json.dumps([spark]))
    (sd / "verdicts.json").write_text(json.dumps({"neutral:x|webapp_project|T": {"synthesis": "s"}}))

    migrate.run(apply=False)
    assert json.loads((sd / "saved_sparks.json").read_text())[0]["a"] == "webapp_project"   # dry run

    migrate.run(apply=True)
    saved = json.loads((sd / "saved_sparks.json").read_text())[0]
    assert saved["a"] == "claude:global/webapp_project"
    assert saved["sig"] == "claude:global/webapp_project|neutral:x|T"
    assert list(json.loads((sd / "verdicts.json").read_text())) == ["claude:global/webapp_project|neutral:x|T"]
    assert any(p.name.startswith("backup-") for p in sd.iterdir())

    capsys.readouterr()
    migrate.run(apply=True)
    assert "Nothing to migrate" in capsys.readouterr().out


def test_record_memory_reports_graph_check():
    from agent_memory_bridge.core import record_memory
    res = record_memory(title="Lonely fact", content="Webapp staging GPU note.", agent="pi",
                        evidence="user:asked in test")
    assert res["graph"]["orphan"] is True
    assert res["graph"]["id"].startswith("neutral:")


def test_slow_graph_check_never_blocks_the_write(monkeypatch):
    import time
    from agent_memory_bridge import core as bcore
    monkeypatch.setattr(check, "check", lambda target, graph=None: time.sleep(5))
    monkeypatch.setattr(bcore, "GRAPH_CHECK_TIMEOUT", 0.2)
    t0 = time.monotonic()
    res = bcore.record_memory(title="Fast write", content="x", agent="pi", evidence="user:asked in test")
    assert time.monotonic() - t0 < 2
    assert "longer than" in res["graph"]["skipped"]
    assert Path(res["file"]).exists()


def test_failing_graph_check_is_reported_not_raised(monkeypatch):
    from agent_memory_bridge.core import record_memory

    def bad(target, graph=None):
        raise RuntimeError("boom")

    monkeypatch.setattr(check, "check", bad)
    res = record_memory(title="Still written", content="x", agent="pi", evidence="user:asked in test")
    assert "boom" in res["graph"]["skipped"]


def test_critical_panel_data_and_write_suggestions(no_llm, tmp_path):
    from agent_memory_bridge.graph import build, links
    a, b = "claude:global/webapp_project", "claude:global/npm_global_prefix"
    links.link(a, b, "conflicting advice", relation="contradicts")
    out = tmp_path / "g.html"
    build.build(out=str(out), quiet=True)
    data = json.loads(re.search(r'<script id="data" type="application/json">(.*?)</script>', out.read_text(), re.S).group(1))
    node = next(n for n in data["nodes"] if n["id"] == b)
    assert node["critical"]["status"] == "disputed"
    assert node["relations"][0]["relation"] == "contradicts"
    (_global_mem() / "extra.md").write_text("Webapp staging GPU deployed. [[npm_global_prefix]]")
    rep = check.check("claude:global/extra")
    assert not rep["orphan"] and a in {s["id"] for s in rep["suggestions"]}
    assert "Compare with" in check.as_text(rep)
    assert len(links.list_links()) == 1
