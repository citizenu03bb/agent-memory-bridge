"""Deterministic lifecycle replay. Model invocations use archived responses."""
from dataclasses import replace
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from threading import Event

from .preindex import Index, Passage, facts


def lifecycle(cases, calls, versions):
    passages = [Passage(c["passage"], c["lang"]) for c in cases]
    raw = {p: calls["-".join((c["topic"], c["lang"], c["side"], "passage"))]["response"]
           for c, p in zip(cases, passages, strict=True)}
    visible = {str(i): p for i, p in enumerate(passages[:60])}
    versions = dict(versions)
    stages = []

    def extract(p):
        return facts(p, raw[p], False)

    with TemporaryDirectory() as tmp:
        path = Path(tmp) / "derived.sqlite"
        index = Index(path)
        started, resume = Event(), Event()

        def sync(name, expected):
            before = index.lookup(visible, versions, visible)
            missing = sum(v is None for v in before.values())
            n = index.refresh(visible, versions, extract).result()
            after = index.lookup(visible, versions, visible)
            with sqlite3.connect(path) as db:
                stored = {r[0] for r in db.execute("SELECT id FROM cache")}
            db.close()
            if (n != expected or missing != n or stored != set(visible)
                    or after != {k: extract(p) for k, p in visible.items()}):
                raise ValueError(f"Lifecycle mismatch: {name}")
            stages.append([name, len(visible), missing, n])

        def blocked(passage):
            started.set()
            if not resume.wait(15):
                raise TimeoutError("Reader waited for writer")
            return extract(passage)

        try:
            sync("cold", 60)
            sync("unchanged", 0)
            visible["60"] = passages[60]
            sync("insert", 1)
            visible["0"] = passages[61]
            sync("edit", 1)
            del visible["1"]
            sync("delete", 0)
            del visible["2"]
            sync("hide", 0)
            visible["2"] = passages[2]
            sync("restore", 1)
            for field in ("model", "prompt", "schema"):
                versions = {lang: replace(v, **{field: "changed-" + field}) for lang, v in versions.items()}
                sync(field, len(visible))
            visible["0"] = passages[62]
            pending = index.refresh(visible, versions, blocked)
            if not started.wait(5):
                raise RuntimeError("No background extraction")
            partial = index.lookup(visible, versions, ["0", "3", "1"])
            if list(partial) != ["0", "3"] or partial["0"] is not None or not partial["3"]:
                raise ValueError("Invalid partial read")
            # A second edit arrives while the first one is still being processed.
            visible["0"] = passages[63]
            resume.set()
            pending.result()
            sync("superseded-build", 1)
            expected = index.lookup(visible, versions, visible)
        finally:
            resume.set()
            index.close()
        path.unlink()
        index = Index(path)
        try:
            sync("rebuild", len(visible))
            if index.lookup(visible, versions, visible) != expected:
                raise ValueError("Non-reproducible rebuild")
        finally:
            index.close()
    return stages
