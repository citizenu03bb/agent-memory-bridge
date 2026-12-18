"""memory_*: shared agent memories through agent-memory-bridge (hostbroker companion plugin).

memory_forget is the broker's own: the bridge has no delete. It only takes a
note of the neutral store that the configured agent recorded (frontmatter
``agent: <agent>``), moves it to ``<state_dir>/forgotten-memories/`` (the owner
can move it back) and drops its row from ``INDEX.md``.
"""

from __future__ import annotations

import os
import re
import shutil
import time
from pathlib import Path

from agent_memory_bridge.config import get_neutral_memory_dir

SLUG_RE = re.compile(r"^[0-9a-z][0-9a-z-]*$")

META: dict = {
    "name": "memory",
    "summary": "Shared cross-agent persistent memories via agent-memory-bridge.",
    "extra": None,
    "options": {
        "command": {
            "type": "str",
            "required": False,
            "default": "~/.local/bin/agent-memory-bridge",
            "description": (
                "Path to the agent-memory-bridge CLI executable "
                "(defaults to PATH lookup or ~/.local/bin/agent-memory-bridge)."
            ),
        },
    },
    "manual_steps": [
        "Ensure agent-memory-bridge is installed and executable on the host.",
    ],
}


def neutral_dir() -> Path:
    return get_neutral_memory_dir()


def _default_command() -> str:
    return shutil.which("agent-memory-bridge") or str(Path.home() / ".local/bin/agent-memory-bridge")


def _resolve_command(options: dict | None = None) -> Path:
    raw = (options or {}).get("command")
    if raw:
        s = str(raw)
        if os.sep not in s and "/" not in s:
            found = shutil.which(s)
            if found:
                return Path(found)
        return Path(s).expanduser()
    return Path(_default_command()).expanduser()


def check_prereqs(options: dict | None = None) -> list[dict]:
    """Check local prerequisites: the agent-memory-bridge executable and neutral store."""
    checks: list[dict] = []
    cmd = _resolve_command(options)
    cmd_ok = cmd.is_file() and os.access(cmd, os.X_OK)
    checks.append({
        "name": "command",
        "ok": cmd_ok,
        "detail": str(cmd) if cmd_ok else f"executable not found: {cmd}",
    })
    store = neutral_dir()
    store_ok = store.is_dir()
    checks.append({
        "name": "neutral_dir",
        "ok": store_ok,
        "detail": str(store) if store_ok else f"directory does not exist yet: {store}",
    })
    return checks


def note_agent(text: str) -> str:
    """The agent: field of a note's YAML frontmatter, unquoted ("" if none)."""
    m = re.match(r"---\n(.*?)\n---", text, re.S)
    if not m:
        return ""
    for line in m.group(1).splitlines():
        if line.startswith("agent:"):
            return line.split(":", 1)[1].strip().strip("'\"")
    return ""


def forget(memory_id: str, agent: str | None = None) -> str:
    from hostbroker import core
    from hostbroker.core import settings

    target_agent = settings.agent if agent is None else agent
    owner_name = core.fill("{owner}")
    slug = memory_id.strip().removeprefix("neutral:").removeprefix("notes/").removesuffix(".md")
    if not SLUG_RE.fullmatch(slug):
        return "memory_id must be the slug of a neutral note (e.g. neutral:2026-12-05-some-title)"
    store = neutral_dir()
    note = store / "notes" / f"{slug}.md"
    if note.is_symlink() or not note.is_file():
        return f"no neutral note {slug} (only notes of the neutral store can be forgotten)"
    owner = note_agent(note.read_text(errors="replace"))
    if owner != target_agent:
        return (
            f"refused: {slug} was recorded by {owner or 'an unknown agent'}, not {target_agent}. "
            f"Only {owner_name} can delete it; tell {owner_name} which note it is."
        )
    with core.write_lock():
        trash = settings.state_dir / "forgotten-memories"
        trash.mkdir(parents=True, exist_ok=True, mode=0o700)
        dest = trash / f"{time.strftime('%Y%m%d-%H%M%S')}-{slug}.md"
        os.replace(note, dest)
        index = store / "INDEX.md"
        try:
            lines = index.read_text().splitlines(keepends=True)
        except OSError:
            lines = []
        kept = [ln for ln in lines if f"(notes/{slug}.md)" not in ln]
        if len(kept) != len(lines):
            tmp = index.with_suffix(".tmp")
            tmp.write_text("".join(kept))
            os.replace(tmp, index)
    return f"forgotten: {slug} (removed from the shared memory; {owner_name} can restore it from {dest})"


def register(broker, options: dict) -> None:
    from hostbroker import core

    amb_bin = _resolve_command(options)

    def _amb(args: list[str], stdin: str | None = None) -> str:
        rc, out, err = core.run([str(amb_bin), *args], stdin=stdin, timeout=90)
        if rc != 0:
            return f"agent-memory-bridge failed (exit {rc}): {core.cap(err.strip(), 2000)}"
        return core.cap(out.strip())

    @broker.tool()
    def memory_list() -> str:
        """List summaries of {owner}'s shared agent memories (Claude Code, Codex and neutral stores)."""
        return _amb(["list"])

    @broker.tool()
    def memory_search(query: str, regex: bool = False) -> str:
        """Search {owner}'s shared agent memories. Use one or two distinctive keywords, not a sentence.

        Snippets are single lines: read the best match with memory_read before answering.
        """
        return _amb(["search", *(["--regex"] if regex else []), "--", query])

    @broker.tool()
    def memory_read(memory_id: str) -> str:
        """Read one shared memory in full, by slug or qualified id (e.g. claude:global/<slug>, neutral:<slug>)."""
        if memory_id.startswith("-"):
            return "invalid memory id"
        return _amb(["read", memory_id])

    @broker.tool(effect="write_local")
    def memory_record(title: str, content: str, kind: str = "fact", evidence: str = "",
                      tags: str = "", scope: str = "shared", links: str = "") -> str:
        """Record a durable finding in the neutral shared memory store.

        Only facts that stay true for any agent (no notes about your own habits).
        kind: fact, preference or convention. scope "shared" needs evidence such as
        file:<path>#<line>, commit:<hash> or user:<date>. tags: comma-separated.
        links: comma-separated qualified ids of existing memories this note builds on
        (adds a Related line). The answer ends with a graph check: if it says the note
        is an orphan or a near-duplicate, link it with memory_link or tell {owner}.
        """
        if kind not in ("fact", "preference", "convention"):
            return "kind must be fact, preference or convention"
        args = ["record", "--title", title, "--agent", core.settings.agent, "--kind", kind, "--scope", scope]
        if evidence:
            args += ["--evidence", evidence]
        if tags:
            args += ["--tags", tags]
        for lid in (x.strip() for x in links.split(",")):
            if lid:
                if lid.startswith("-"):
                    return "invalid memory id in links"
                args += ["--links", lid]
        return _amb(args, stdin=content)

    def _link(op: str, src: str, dst: str, reason: str) -> str:
        if src.startswith("-") or dst.startswith("-"):
            return "invalid memory id"
        if len(reason.strip()) < 5:
            return "reason is required: say why these two memories belong together"
        return _amb([op, src, dst, "--reason", reason, "--agent", core.settings.agent])

    @broker.tool(effect="write_local")
    def memory_link(src: str, dst: str, reason: str) -> str:
        """Link two existing shared memories, by qualified id (claude:global/<slug>, neutral:<slug>…).

        Only when one genuinely depends on, extends or corrects the other, and say why in
        reason. Never link because two notes merely look similar. Memory files are not
        changed; the link goes to the shared links log that every agent reads.
        """
        return _link("link", src, dst, reason)

    @broker.tool(effect="write_local")
    def memory_unlink(src: str, dst: str, reason: str) -> str:
        """Remove a link made with memory_link (reason: why it no longer holds)."""
        return _link("unlink", src, dst, reason)

    @broker.tool()
    def memory_graph() -> str:
        """Structure of {owner}'s shared memory: health, bridge notes, orphans, structural gaps,
        near-duplicates (JSON). Use it when {owner} asks what is isolated, central or missing
        in their memory, before suggesting links."""
        return _amb(["graph", "report"])

    @broker.tool(effect="write_local")
    def memory_forget(memory_id: str) -> str:
        """Delete a note you recorded with memory_record (neutral store, agent {agent}).

        Use it when {owner} asks you to delete one of your notes, or to drop a to-do note
        once it is done. Find its id with memory_search (e.g. neutral:<slug>). Notes
        written by other agents are refused: tell {owner} which one instead. {owner} can
        restore a forgotten note.
        """
        return forget(memory_id)
