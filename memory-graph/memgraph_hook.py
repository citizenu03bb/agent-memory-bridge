#!/usr/bin/env python3
"""Claude Code PostToolUse adapter kept at its old path.

Forwards the hook event to `agent-memory-bridge graph check --format claude-hook`.
Silent (exit 0, no output) when the bridge is not installed or the check fails,
so it never blocks an edit. New installs can point the hook at the command directly.
"""
import os
import shutil
import subprocess
import sys


def main():
    exe = shutil.which("agent-memory-bridge") or os.path.expanduser("~/.local/bin/agent-memory-bridge")
    if not os.access(exe, os.X_OK):
        return
    event = sys.stdin.read()
    try:
        p = subprocess.run([exe, "graph", "check", "--format", "claude-hook"], input=event,
                           capture_output=True, text=True, timeout=20)
    except Exception:
        return
    if p.returncode == 0 and p.stdout.strip():
        sys.stdout.write(p.stdout)


if __name__ == "__main__":
    main()
