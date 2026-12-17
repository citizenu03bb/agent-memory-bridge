#!/usr/bin/env python3
"""Kept at its old path for MCP clients registered against it.

The memory-graph tools now live in the bridge's own MCP server; this execs
`agent-memory-mcp`. New registrations should run that command directly.
"""
import os
import shutil
import sys

exe = shutil.which("agent-memory-mcp") or os.path.expanduser("~/.local/bin/agent-memory-mcp")
if not os.access(exe, os.X_OK):
    sys.stderr.write("agent-memory-mcp is not installed (uv tool install agent-memory-bridge)\n")
    sys.exit(1)
os.execv(exe, [exe] + sys.argv[1:])
