import json
import subprocess
import sys
from pathlib import Path

HOOK = Path(__file__).resolve().parent.parent / "scripts" / "antigravity_memory_hook.py"


def run_hook(tmp_path, payload, bin_path, **extra_env):
    env = {
        "PATH": "/usr/bin:/bin",
        "HOME": str(tmp_path),
        "AMB_BIN": str(bin_path),
        "AMB_HOOK_STATE_DIR": str(tmp_path / "state"),
        **extra_env,
    }
    stdin = payload if isinstance(payload, str) else json.dumps(payload)
    proc = subprocess.run(
        [sys.executable, str(HOOK)], input=stdin, capture_output=True, text=True, env=env
    )
    assert proc.returncode == 0, proc.stderr
    return json.loads(proc.stdout)


def fake_bin(tmp_path, output="=== NEUTRAL ===\n- note-a", code=0):
    path = tmp_path / "fake-amb"
    path.write_text(f"#!/bin/sh\nprintf '%s' '{output}'\nexit {code}\n")
    path.chmod(0o755)
    return path


def test_session_start_injects_once_per_conversation(tmp_path):
    binary = fake_bin(tmp_path)
    first = run_hook(
        tmp_path,
        {"conversationId": "c1", "hookEventName": "SessionStart"},
        binary,
    )
    message = first["injectSteps"][0]["systemMessage"]["systemMessage"]
    assert message.startswith("[agent-memory-bridge]")
    assert "note-a" in message
    # duplicate SessionStart for the same conversation is skipped
    assert (
        run_hook(
            tmp_path,
            {"conversationId": "c1", "hookEventName": "SessionStart"},
            binary,
        )
        == {}
    )
    # new conversation gets injected
    assert "injectSteps" in run_hook(
        tmp_path,
        {"conversationId": "c2", "hookEventName": "SessionStart"},
        binary,
    )


def test_session_start_without_conversation_id_injects(tmp_path):
    binary = fake_bin(tmp_path)
    out = run_hook(tmp_path, {"hookEventName": "SessionStart"}, binary)
    message = out["injectSteps"][0]["systemMessage"]["systemMessage"]
    assert "note-a" in message


def test_legacy_pre_invocation_injects_once_per_conversation(tmp_path):
    binary = fake_bin(tmp_path)
    first = run_hook(tmp_path, {"conversationId": "c1", "invocationNum": 0}, binary)
    message = first["injectSteps"][0]["systemMessage"]["systemMessage"]
    assert message.startswith("[agent-memory-bridge]")
    assert "note-a" in message
    assert run_hook(tmp_path, {"conversationId": "c1", "invocationNum": 1}, binary) == {}
    # next user turn restarts at 0, but persistent systemMessage must NOT be duplicated
    assert run_hook(tmp_path, {"conversationId": "c1", "invocationNum": 0}, binary) == {}
    # a new conversation is still served
    assert "injectSteps" in run_hook(tmp_path, {"conversationId": "c2", "invocationNum": 0}, binary)


def test_without_invocation_num_falls_back_to_once_per_conversation(tmp_path):
    binary = fake_bin(tmp_path)
    assert "injectSteps" in run_hook(tmp_path, {"conversationId": "c1"}, binary)
    assert run_hook(tmp_path, {"conversationId": "c1"}, binary) == {}
    assert "injectSteps" in run_hook(tmp_path, {"conversationId": "c2"}, binary)


def test_truncates_long_index(tmp_path):
    binary = fake_bin(tmp_path, output="x" * 500)
    out = run_hook(tmp_path, {"conversationId": "c1"}, binary, AMB_HOOK_MAX_CHARS="100")
    message = out["injectSteps"][0]["systemMessage"]["systemMessage"]
    assert "truncated" in message
    assert "x" * 100 in message and "x" * 101 not in message


def test_truncates_neutral_table_keeping_newest_rows(tmp_path):
    listing = "\n".join(
        [
            "=== CLAUDE CODE MEMORIES ===",
            "- **global**: 1 file(s)",
            "",
            "=== NEUTRAL AGENT MEMORIES (/tmp/notes) ===",
            "| Date | Title | Agent |",
            "| :--- | :---- | :---- |",
            "| 2026-10-01 | Oldest note entry one | antigravity |",
            "| 2026-10-02 | Older note entry two | antigravity |",
            "| 2026-12-21 | Recent note entry three | cli |",
            "| 2026-12-22 | Newest note entry four | cli |",
        ]
    )
    binary = fake_bin(tmp_path, output=listing)
    # Cap large enough for header + notice + newest 2 rows, smaller than full listing
    cap = len(listing) - 60
    out = run_hook(
        tmp_path,
        {"conversationId": "c1", "hookEventName": "SessionStart"},
        binary,
        AMB_HOOK_MAX_CHARS=str(cap),
    )
    message = out["injectSteps"][0]["systemMessage"]["systemMessage"]
    assert "older neutral note(s) omitted" in message
    assert "2026-10-01 | Oldest note entry one" not in message
    assert "2026-12-22 | Newest note entry four" in message
    assert "=== CLAUDE CODE MEMORIES ===" in message
    assert "| Date | Title | Agent |" in message


def test_failures_yield_empty_object(tmp_path):
    binary = fake_bin(tmp_path, code=1)
    assert run_hook(tmp_path, {"conversationId": "c1"}, binary) == {}
    assert run_hook(tmp_path, "not json", binary) == {}
    assert run_hook(tmp_path, {"invocationNum": 1}, binary) == {}
    assert run_hook(tmp_path, {"conversationId": "c9"}, tmp_path / "missing") == {}


def test_conversation_id_cannot_escape_state_dir(tmp_path):
    binary = fake_bin(tmp_path)
    run_hook(tmp_path, {"conversationId": "../../evil"}, binary)
    assert not (tmp_path / "evil").exists()
    assert list((tmp_path / "state" / "seen").iterdir())
