"""Rewrite short note ids in the graph's saved state to qualified catalog ids.

Notes of the home Claude Code memory used to be keyed by their bare slug
(`quorum_skill_state`); they are now `claude:global/quorum_skill_state`, like
every other note. Saved sparks, the deepen queue and quorum verdicts carry
those ids (and signatures built from them), so they are rewritten here.
Idempotent; a dry run by default; the old files are copied aside first.
"""
import json
import os
import shutil
import time

from . import core

FILES = ("saved_sparks.json", "deepen_queue.json", "verdicts.json")


def legacy_map():
    from agent_memory_bridge.core import build_catalog
    return {k.split("/", 1)[1]: k for k in build_catalog() if k.startswith("claude:global/")}


def _sig(a, b, title):
    return "|".join(sorted([a, b])) + "|" + (title or "")


def _remap_entry(e, m):
    out = dict(e)
    for k in ("a", "b"):
        if isinstance(out.get(k), str) and out[k] in m:
            out[k] = m[out[k]]
    if isinstance(out.get("a"), str) and isinstance(out.get("b"), str):
        out["sig"] = _sig(out["a"], out["b"], out.get("title"))
    return out


def _remap_sig(sig, m):
    parts = sig.split("|", 2)
    if len(parts) != 3:
        return sig
    a, b, title = parts
    return _sig(m.get(a, a), m.get(b, b), title)


def migrate_state(state_dir, m):
    """{filename: (old, new)} for each state file that changes."""
    changes = {}
    for name in FILES:
        path = os.path.join(state_dir, name)
        try:
            with open(path, encoding="utf-8") as f:
                old = json.load(f)
        except (OSError, ValueError):
            continue
        if name == "verdicts.json" and isinstance(old, dict):
            new = {_remap_sig(k, m): v for k, v in old.items()}
        elif isinstance(old, list):
            new = [_remap_entry(e, m) if isinstance(e, dict) else e for e in old]
        else:
            continue
        if new != old:
            changes[name] = (old, new)
    return changes


def run(apply=False, state_dir=None, mapping=None):
    state_dir = state_dir or core.state_dir()
    m = legacy_map() if mapping is None else mapping
    changes = migrate_state(state_dir, m)
    if not changes:
        print(f"Nothing to migrate in {state_dir}.")
        return 0
    for name, (old, new) in changes.items():
        n = len(new)
        print(f"  [{'UPDATING' if apply else 'WOULD UPDATE'}] {name} ({n} entr{'y' if n == 1 else 'ies'})")
    if not apply:
        print("Dry run. Run with --apply to write the changes.")
        return 0
    backup = os.path.join(state_dir, "backup-" + time.strftime("%Y%m%d-%H%M%S"))
    os.makedirs(backup, exist_ok=True)
    for name, (_, new) in changes.items():
        path = os.path.join(state_dir, name)
        shutil.copy2(path, os.path.join(backup, name))
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(new, f, ensure_ascii=False, indent=2)
        os.replace(tmp, path)
    print(f"Migrated {len(changes)} file(s); originals in {backup}")
    return 0
