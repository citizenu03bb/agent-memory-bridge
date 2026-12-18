"""Versioned graph snapshots: dedup, isolated restore and verified rebuild."""
import json
import stat

import pytest

from agent_memory_bridge import core, snapshots
from agent_memory_bridge.graph import links


def note(slug, body, **meta):
    path = core.get_neutral_notes_dir(create=True) / f"{slug}.md"
    path.write_text(core.serialize_frontmatter({"date": "2026-03-01", "scope": "shared", **meta}, body))
    return f"neutral:{slug}"


@pytest.fixture
def store():
    old = note("old", "Gateway port is 443.")
    new = note("new", "Gateway port now uses 8443.")
    links.link(new, old, "verified rollout", "tester", "supersedes")
    return old, new


def test_versions_are_deduplicated_and_private(store):
    first = snapshots.snapshot("tester", "baseline")
    assert not first["unchanged"] and first["links"] == 1
    assert snapshots.snapshot("tester")["unchanged"]
    objects = sorted((snapshots.root() / "objects").rglob("*.xz"))
    note("third", "Gateway timeout is 30s.")
    second = snapshots.snapshot("tester", "added timeout")
    assert second["version"] != first["version"]
    assert len(sorted((snapshots.root() / "objects").rglob("*.xz"))) - len(objects) == 1  # only the new note
    assert [v["reason"] for v in snapshots.versions()] == ["baseline", "added timeout"]
    for path in [snapshots.root(), *snapshots.root().rglob("*")]:
        assert not stat.S_IMODE(path.stat().st_mode) & 0o077


def test_verify_rebuilds_the_same_graph(store):
    version = snapshots.snapshot("tester")["version"]
    result = snapshots.verify(version[:8])
    assert result["ok"] and result["links"] == 1
    manifest = json.loads((snapshots.root() / "versions" / f"{version}.json").read_text())
    assert manifest["fingerprint"]["status"] == {store[0]: "superseded"}
    assert any(name.startswith("claude/") for name in manifest["files"])


def test_restore_is_isolated_and_reproduces_history(store, tmp_path):
    old, new = store
    version = snapshots.snapshot("tester")["version"]
    live = core.get_neutral_notes_dir() / "old.md"
    live.write_text(live.read_text().replace("443", "444"))
    links.unlink(new, old, "testing restore", "tester")
    target = tmp_path / "restored"
    result = snapshots.restore(version, str(target))
    assert result["ok"] and "443" in (target / "neutral/notes/old.md").read_text()
    assert "444" in live.read_text() and not links.active_links()
    assert result["env"]["AMB_NEUTRAL_DIR"] == str(target / "neutral")
    for path in [target, *target.rglob("*")]:
        assert not stat.S_IMODE(path.stat().st_mode) & 0o077
    assert snapshots.verify(version)["ok"]  # the stored version is still sound


def test_restore_refuses_unsafe_targets(store, tmp_path):
    version = snapshots.snapshot("tester")["version"]
    busy = tmp_path / "busy"
    busy.mkdir()
    (busy / "x").write_text("keep")
    with pytest.raises(ValueError, match="not empty"):
        snapshots.restore(version, str(busy))
    with pytest.raises(ValueError, match="outside the live stores"):
        snapshots.restore(version, str(core.get_neutral_memory_dir() / "restored"))


def test_corruption_is_detected(store):
    version = snapshots.snapshot("tester")["version"]
    victim = next((snapshots.root() / "objects").rglob("*.xz"))
    import lzma
    victim.write_bytes(lzma.compress(b"tampered"))
    with pytest.raises(ValueError, match="Corrupt snapshot object"):
        snapshots.verify(version)


def test_cli_roundtrip(store, tmp_path, capsys):
    from agent_memory_bridge.cli import main
    assert main(["graph", "snapshot", "--agent", "tester", "--reason", "cli"]) == 0
    version = json.loads(capsys.readouterr().out)["version"]
    assert main(["graph", "verify"]) == 0
    assert json.loads(capsys.readouterr().out)["ok"]
    assert main(["graph", "restore", version, "--to", str(tmp_path / "out")]) == 0
    assert json.loads(capsys.readouterr().out)["ok"]
    assert main(["graph", "verify", "nope"]) == 1
