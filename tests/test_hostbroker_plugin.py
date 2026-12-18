"""Tests for agent_memory_bridge.hostbroker_plugin."""

from __future__ import annotations

import importlib.util
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from agent_memory_bridge import hostbroker_plugin as plugin

HAS_HOSTBROKER = importlib.util.find_spec("hostbroker") is not None


@unittest.skipUnless(HAS_HOSTBROKER, "nanobot-host-broker not installed")
class MemoryForget(unittest.TestCase):
    def setUp(self):
        from hostbroker.core import settings

        self.tmp = Path(tempfile.mkdtemp(prefix="forget-test-"))
        self._env_xdg = os.environ.get("XDG_DATA_HOME")
        self._env_amb = os.environ.get("AMB_NEUTRAL_DIR")
        self._env_legacy = os.environ.get("NEUTRAL_MEMORY_DIR")
        os.environ.pop("AMB_NEUTRAL_DIR", None)
        os.environ.pop("NEUTRAL_MEMORY_DIR", None)
        os.environ["XDG_DATA_HOME"] = str(self.tmp / "data")
        self._state = settings.state_dir
        self._agent = settings.agent
        self._owner = settings.owner
        settings.state_dir = self.tmp / "state"
        settings.agent = "nanobot"
        settings.owner = "Alice"

        self.notes = self.tmp / "data" / "agent-memory" / "notes"
        self.notes.mkdir(parents=True)
        self.index = self.notes.parent / "INDEX.md"
        rows = ""
        for slug, agent in (
            ("2026-12-05-mine", "nanobot"),
            ("2026-12-05-theirs", '"claude-code"'),
            ("2026-12-05-other", "helperbot"),
        ):
            (self.notes / f"{slug}.md").write_text(f"---\ntitle: t\nagent: {agent}\n---\n\nbody\n")
            rows += f"| 2026-12-05 | t | x | | shared | fact | e | [notes/{slug}.md](notes/{slug}.md) |\n"
        self.index.write_text("# Index\n\n| Date |\n" + rows)

    def tearDown(self):
        from hostbroker.core import settings

        settings.state_dir = self._state
        settings.agent = self._agent
        settings.owner = self._owner
        for key, val in (
            ("XDG_DATA_HOME", self._env_xdg),
            ("AMB_NEUTRAL_DIR", self._env_amb),
            ("NEUTRAL_MEMORY_DIR", self._env_legacy),
        ):
            if val is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = val
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_forgets_own_note_only(self):
        out = plugin.forget("neutral:2026-12-05-mine")
        self.assertTrue(out.startswith("forgotten: 2026-12-05-mine"), out)
        self.assertIn("Alice can restore it", out)
        self.assertFalse((self.notes / "2026-12-05-mine.md").exists())
        self.assertEqual(len(list((self.tmp / "state" / "forgotten-memories").iterdir())), 1)
        self.assertNotIn("2026-12-05-mine", self.index.read_text())
        self.assertIn("2026-12-05-theirs", self.index.read_text())

        out = plugin.forget("2026-12-05-theirs")
        self.assertIn("recorded by claude-code, not nanobot", out)
        self.assertIn("Only Alice can delete it", out)
        self.assertTrue((self.notes / "2026-12-05-theirs.md").exists())

    def test_uses_settings_agent_by_default(self):
        from hostbroker.core import settings

        settings.agent = "helperbot"
        out = plugin.forget("neutral:2026-12-05-other")
        self.assertTrue(out.startswith("forgotten: 2026-12-05-other"), out)
        self.assertFalse((self.notes / "2026-12-05-other.md").exists())

        out = plugin.forget("neutral:2026-12-05-mine")
        self.assertIn("recorded by nanobot, not helperbot", out)

    def test_bad_ids(self):
        for bad in ("../x", "claude:global/foo", "-r", "Notes/X", ""):
            self.assertIn("memory_id must be", plugin.forget(bad), bad)
        self.assertIn("no neutral note", plugin.forget("neutral:nope"))
        (self.notes / "link.md").symlink_to(self.notes / "2026-12-05-mine.md")
        self.assertIn("no neutral note", plugin.forget("link"))


@unittest.skipUnless(HAS_HOSTBROKER, "nanobot-host-broker not installed")
class TestPluginTools(unittest.TestCase):
    def setUp(self):
        from hostbroker.core import Broker, settings

        self._agent = settings.agent
        self._owner = settings.owner
        settings.agent = "testbot"
        settings.owner = "Alice"

        self.broker = Broker("test")
        self.funcs: dict = {}
        orig_tool = self.broker.tool

        def capture_tool(name=None, **kw):
            dec = orig_tool(name=name, **kw)

            def wrap(fn):
                res = dec(fn)
                self.funcs[name or fn.__name__] = fn
                return res

            return wrap

        self.broker.tool = capture_tool
        plugin.register(self.broker, {"command": "/fake/bin/agent-memory-bridge"})

    def tearDown(self):
        from hostbroker.core import settings

        settings.agent = self._agent
        settings.owner = self._owner

    def test_registers_all_eight_tools_and_effects(self):
        expected_effects = {
            "memory_list": "read",
            "memory_search": "read",
            "memory_read": "read",
            "memory_record": "write_local",
            "memory_link": "write_local",
            "memory_unlink": "write_local",
            "memory_graph": "read",
            "memory_forget": "write_local",
        }
        self.assertEqual(sorted(self.funcs), sorted(expected_effects))
        for name, effect in expected_effects.items():
            self.assertEqual(self.broker.tool_meta[name]["effect"], effect, name)

    def test_descriptions_fill_owner_and_agent(self):
        import asyncio

        tools = asyncio.run(self.broker.mcp.list_tools())
        by_name = {t.name: t.description or "" for t in tools}
        self.assertIn("Alice", by_name["memory_list"])
        self.assertIn("Alice", by_name["memory_search"])
        self.assertIn("Alice", by_name["memory_graph"])
        self.assertIn("Alice", by_name["memory_forget"])
        self.assertIn("testbot", by_name["memory_forget"])
        for name, desc in by_name.items():
            self.assertNotIn("{owner}", desc, name)
            self.assertNotIn("{agent}", desc, name)

    def test_memory_read_validation_and_call(self):
        self.assertEqual(self.funcs["memory_read"]("-bad"), "invalid memory id")
        with patch("hostbroker.core.run", return_value=(0, "note body\n", "")) as mock_run:
            out = self.funcs["memory_read"]("neutral:2026-12-05-test")
        self.assertEqual(out, "note body")
        mock_run.assert_called_once_with(
            ["/fake/bin/agent-memory-bridge", "read", "neutral:2026-12-05-test"],
            stdin=None,
            timeout=90,
        )

    def test_memory_search_flags(self):
        with patch("hostbroker.core.run", return_value=(0, "hit", "")) as mock_run:
            self.assertEqual(self.funcs["memory_search"]("foo"), "hit")
            mock_run.assert_called_once_with(
                ["/fake/bin/agent-memory-bridge", "search", "--", "foo"],
                stdin=None,
                timeout=90,
            )
        with patch("hostbroker.core.run", return_value=(0, "hit", "")) as mock_run:
            self.assertEqual(self.funcs["memory_search"]("foo.*bar", regex=True), "hit")
            mock_run.assert_called_once_with(
                ["/fake/bin/agent-memory-bridge", "search", "--regex", "--", "foo.*bar"],
                stdin=None,
                timeout=90,
            )

    def test_memory_record_validation_and_agent(self):
        self.assertEqual(
            self.funcs["memory_record"]("t", "body", kind="invalid"),
            "kind must be fact, preference or convention",
        )
        self.assertEqual(
            self.funcs["memory_record"]("t", "body", links="neutral:ok, -evil"),
            "invalid memory id in links",
        )
        with patch("hostbroker.core.run", return_value=(0, "recorded", "")) as mock_run:
            out = self.funcs["memory_record"](
                "My Title",
                "My Body",
                kind="convention",
                evidence="user:2026-12-18",
                tags="a,b",
                scope="shared",
                links="neutral:one, claude:global/two",
            )
        self.assertEqual(out, "recorded")
        mock_run.assert_called_once_with(
            [
                "/fake/bin/agent-memory-bridge",
                "record",
                "--title", "My Title",
                "--agent", "testbot",
                "--kind", "convention",
                "--scope", "shared",
                "--evidence", "user:2026-12-18",
                "--tags", "a,b",
                "--links", "neutral:one",
                "--links", "claude:global/two",
            ],
            stdin="My Body",
            timeout=90,
        )

    def test_memory_link_and_unlink_validation(self):
        self.assertEqual(self.funcs["memory_link"]("-a", "neutral:b", "valid reason"), "invalid memory id")
        self.assertEqual(self.funcs["memory_link"]("neutral:a", "-b", "valid reason"), "invalid memory id")
        self.assertIn("reason is required", self.funcs["memory_link"]("neutral:a", "neutral:b", "no"))
        self.assertIn("reason is required", self.funcs["memory_unlink"]("neutral:a", "neutral:b", "   "))

        with patch("hostbroker.core.run", return_value=(0, "linked", "")) as mock_run:
            out = self.funcs["memory_link"]("neutral:a", "neutral:b", "depends on config")
        self.assertEqual(out, "linked")
        mock_run.assert_called_once_with(
            [
                "/fake/bin/agent-memory-bridge",
                "link", "neutral:a", "neutral:b",
                "--reason", "depends on config",
                "--agent", "testbot",
            ],
            stdin=None,
            timeout=90,
        )

        with patch("hostbroker.core.run", return_value=(0, "unlinked", "")) as mock_run:
            out = self.funcs["memory_unlink"]("neutral:a", "neutral:b", "no longer applies")
        self.assertEqual(out, "unlinked")
        mock_run.assert_called_once_with(
            [
                "/fake/bin/agent-memory-bridge",
                "unlink", "neutral:a", "neutral:b",
                "--reason", "no longer applies",
                "--agent", "testbot",
            ],
            stdin=None,
            timeout=90,
        )

    def test_cli_failure_propagates_error(self):
        with patch("hostbroker.core.run", return_value=(2, "", "boom")):
            out = self.funcs["memory_list"]()
        self.assertIn("agent-memory-bridge failed (exit 2): boom", out)


class TestPrereqsAndMeta(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="prereq-test-"))
        self._env_amb = os.environ.get("AMB_NEUTRAL_DIR")
        os.environ["AMB_NEUTRAL_DIR"] = str(self.tmp / "neutral")

    def tearDown(self):
        if self._env_amb is None:
            os.environ.pop("AMB_NEUTRAL_DIR", None)
        else:
            os.environ["AMB_NEUTRAL_DIR"] = self._env_amb
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_meta_shape(self):
        self.assertEqual(plugin.META["name"], "memory")
        self.assertTrue(plugin.META["summary"])
        self.assertIn("command", plugin.META["options"])
        self.assertIsInstance(plugin.META["manual_steps"], list)

    def test_check_prereqs_missing_and_present(self):
        fake_bin = self.tmp / "agent-memory-bridge"
        checks = {c["name"]: c for c in plugin.check_prereqs({"command": str(fake_bin)})}
        self.assertFalse(checks["command"]["ok"])
        self.assertFalse(checks["neutral_dir"]["ok"])

        fake_bin.write_text("#!/bin/sh\nexit 0\n")
        fake_bin.chmod(fake_bin.stat().st_mode | stat.S_IXUSR)
        (self.tmp / "neutral").mkdir()

        checks = {c["name"]: c for c in plugin.check_prereqs({"command": str(fake_bin)})}
        self.assertTrue(checks["command"]["ok"])
        self.assertTrue(checks["neutral_dir"]["ok"])

    def test_import_without_hostbroker(self):
        src_dir = str(Path(__file__).resolve().parent.parent / "src")
        code = (
            "import sys\n"
            "sys.modules['hostbroker'] = None\n"
            "import agent_memory_bridge.hostbroker_plugin as p\n"
            "assert p.META['name'] == 'memory'\n"
            "assert isinstance(p.check_prereqs({}), list)\n"
        )
        env = dict(os.environ, PYTHONPATH=src_dir)
        res = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True, timeout=15)
        self.assertEqual(res.returncode, 0, res.stderr)


if __name__ == "__main__":
    unittest.main()
