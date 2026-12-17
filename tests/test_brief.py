"""Small-context retrieval and fail-visible critical omissions."""
import json
import sys
from types import SimpleNamespace

import pytest

from agent_memory_bridge import brief
from agent_memory_bridge.cli import main
from agent_memory_bridge.core import get_neutral_notes_dir
from agent_memory_bridge.graph import links


def note(name, text, project="demo", tags=""):
    path = get_neutral_notes_dir() / (name + ".md")
    scope = "project:" + project if project else "shared"
    path.write_text(f"---\nscope: {scope}\ntags: [{tags}]\nevidence: user:fixture\n---\n{text}")
    return "neutral:" + name


def result(task="gateway", project="demo", budget=1500):
    return json.loads(brief.brief(project, task, budget, "json"))


def test_project_graph_tags_and_no_cross_project_analogies():
    a = note("a", "Gateway configuration [[b]]")
    b = note("b", "Bind exclusively to localhost")
    c = note("c", "Unrelated note", tags="gateway")
    note("other", "Gateway configuration [[a]]", "foreign", "pinned")
    note("weak", "Generic gateway advice", "")
    note("distant", "Gateway details\nSeparate configuration", "")
    shared = note("common", "Gateway configuration handbook", "")
    entries = result("gateway configuration")["entries"]
    assert {e["id"] for e in entries} == {a, b, c, shared}
    assert all(e["source"] == "user:fixture" for e in entries)
    assert result("webapp", "webapp")["entries"]
    assert not result("IMPOSTOR")["entries"]


def test_reformulation_without_overlap_and_pinned_project():
    pin = note("guard", "Keep credentials offline", tags="pinned")
    shared = note("shared", "Unrelated rule", "", "pinned:demo")
    note("unpinned", "Make a backup first")
    data = result("préserver les secrets")
    assert data["coverage"] == "unknown"
    assert {e["id"] for e in data["entries"]} == {pin, shared}
    assert not result("préserver les secrets", "other")["entries"]


def test_redirect_dedup_and_conflict():
    a = note("a", "Gateway use OLD", tags="pinned")
    b = note("b", "Gateway use NEW")
    c = note("c", "Gateway use FINAL")
    links.link(b, a, "update", relation="supersedes")
    links.link(c, b, "correction", relation="supersedes")
    text = brief.brief("demo", "gateway")
    assert "OLD" not in text and "NEW" not in text and text.count("FINAL") == 1
    assert a in text and c in text and "superseded" in text
    d = note("d", "DO NOT IMPORT", "outside")
    links.link(c, d, "disagreement", relation="contradicts")
    text = brief.brief("demo", "gateway")
    assert "FINAL" not in text and "DO NOT IMPORT" not in text
    assert d in text and c in text and "conflicts" in text


def test_cross_project_correction_id_only():
    old = note("past", "gateway retired")
    new = note("latest", "confidential", "other")
    links.link(new, old, "replaced", relation="supersedes")
    assert result()["entries"] == [{"id": old, "current": new, "status": "superseded"}]


def test_pins_never_silently_disappear(capsys):
    pin = note("long", "é" * 250, tags="pinned")
    text = brief.brief("demo", "empty", 160)
    assert text.startswith("MISSING PINS: " + pin) and len(text.encode()) <= 160
    data = result(budget=230)
    assert data["missing_pins"] == [pin] and data["omitted"] == 1
    assert main(["brief", "--task", "empty", "--project", "demo", "--budget", "10"]) == 1
    assert "Budget too small" in capsys.readouterr().err


@pytest.mark.parametrize("fmt", ["text", "json"])
def test_full_serialized_token_budget(fmt, monkeypatch, capsys):
    class Local:
        @staticmethod
        def from_file(path):
            return Local()

        def no_truncation(self):
            self.full = True

        def no_padding(self):
            self.padding = False

        def encode(self, text, add_special_tokens):
            assert self.full and not self.padding and not add_special_tokens
            return SimpleNamespace(ids=list(text))

    monkeypatch.setitem(sys.modules, "tokenizers", SimpleNamespace(Tokenizer=Local))
    monkeypatch.setenv("AMB_TOKENIZER_JSON", "fixture")
    note("a", "gateway " + "é" * 200)
    full = brief.brief("demo", "gateway", 900, fmt)
    assert "exact:local-tokenizer" in full and "é" in full
    for limit in [len(full), len(full) - 1]:
        assert main(["brief", "--project", "demo", "--task", "gateway",
                     "--budget", str(limit), "--format", fmt]) == 0
        actual = capsys.readouterr().out
        assert len(actual) <= limit
        assert (actual == full) == (limit == len(full))


def test_invalid_tokenizer_fails_closed(monkeypatch):
    monkeypatch.setenv("AMB_TOKENIZER_JSON", "/does/not/exist")
    with pytest.raises(ValueError, match="AMB_TOKENIZER_JSON"):
        result()


@pytest.mark.asyncio
async def test_mcp_matches_cli():
    from agent_memory_bridge.mcp_server import app, ToolError
    note("test", "gateway troubleshooting")
    args = {"project": "demo", "task": "gateway", "budget": 450}
    response = await app.call_tool("memory_brief", args)
    assert response.content[0].text == brief.brief(**args)
    with pytest.raises(ToolError):
        await app.call_tool("memory_brief", {**args, "budget": 5})


@pytest.mark.parametrize("data", [b"\xff", b"---\ntags: [pinned\n---\nsecret"])
def test_unreadable_pin_never_silent(data):
    (get_neutral_notes_dir() / "broken.md").write_bytes(data)
    with pytest.raises(ValueError, match="pins.*neutral:broken"):
        result()


def test_competing_successor_found_without_predecessor_cannot_give_advice():
    old = note("base", "obsolete")
    one = note("revision", "gateway use port 9999")
    other = note("alternative", "use port 8888")
    for new in (one, other):
        links.link(new, old, "update", relation="supersedes")
    answer = brief.brief("demo", "gateway")
    assert all(x in answer for x in [old, one, other, "disputed"])
    assert "9999" not in answer and "8888" not in answer
