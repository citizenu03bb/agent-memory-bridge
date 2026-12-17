"""Experimental, disposable passage cache. No production imports of this module."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import dataclass
import hashlib
import json
import re
import sqlite3

from . import properties_report as ref


@dataclass(frozen=True)
class Passage:
    text: str
    lang: str


@dataclass(frozen=True)
class Version:
    model: str
    prompt: str
    schema: str

    def key(self, passage):
        return (hashlib.sha256(passage.text.encode()).hexdigest(), self.model, self.prompt, self.schema)


def facts(passage, response, multi):
    """Retain citations only when the cited evidence is present in the passage."""
    data = json.loads(response)
    if multi and (not isinstance(data, dict) or set(data) != {"facts"} or not isinstance(data["facts"], list)
                  or len(data["facts"]) > 4):
        raise ValueError("Invalid fact list")
    result = []
    for row in data["facts"] if multi else [data]:
        required = {"observed_property", "observed_unit", "quote"}
        if multi:
            required.update(("entity", "value"))
        if not isinstance(row, dict) or set(row) != required or not all(isinstance(v, str) for v in row.values()):
            raise ValueError("Invalid fact")
        quote, unit = row["quote"], row["observed_unit"]
        if not quote.strip() or quote not in passage.text:
            continue
        if multi:
            entity, value = row["entity"], row["value"]
            if not entity or not re.search(r"(?<!\w)" + re.escape(entity) + r"(?!\w)", quote):
                continue
            if not re.fullmatch(r"\d+(?:[.,]\d+)?", value) or not re.search(
                    r"(?<![\w.,])" + re.escape(value) + r"\s*" + re.escape(unit) + r"(?![\w/])", quote):
                continue
        else:
            match = re.search(r"\d+(?:[.,]\d+)?", quote)
            value = match.group() if match and unit != "none" else quote
        fact = dict(row, value=value, context=passage.text)
        if fact not in result:
            result.append(fact)
    return result


def compatible(passage, question, fact):
    if "entity" in fact and fact["entity"] != question.get("entity"):
        return False
    fields = {k: question.get(k) for k in ("requested_property", "requested_unit")}
    fields.update({k: fact[k] for k in ("observed_property", "observed_unit", "quote")})
    return ref.verify(passage.lang, passage.text, "structured", json.dumps(fields))["accepted"]


class Index:
    """One complete visible snapshot per index. Readers never wait for the worker."""
    def __init__(self, path):
        self.path = path
        self.worker = ThreadPoolExecutor(max_workers=1)

    def close(self):
        self.worker.shutdown()

    def refresh(self, visible, versions, extract):
        return self.worker.submit(self._sync, dict(visible), dict(versions), extract)

    def _sync(self, sources, versions, extract):
        keys = {k: versions[v.lang].key(v) for k, v in sources.items()}
        with closing(sqlite3.connect(self.path, isolation_level=None)) as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("CREATE TABLE IF NOT EXISTS cache "
                       "(id TEXT PRIMARY KEY, content TEXT, model TEXT, prompt TEXT, schema TEXT, facts TEXT)")
            pending = dict(sources)
            for key, *old in db.execute("SELECT id,content,model,prompt,schema FROM cache").fetchall():
                if tuple(old) == keys.get(key):
                    del pending[key]
                else:
                    db.execute("DELETE FROM cache WHERE id=?", (key,))
            for key, passage in pending.items():
                values = extract(passage)
                db.execute("INSERT INTO cache VALUES (?,?,?,?,?,?)", (key, *keys[key], json.dumps(values)))
        return len(pending)

    def lookup(self, visible, versions, ranked):
        # Recheck the live snapshot even when a refresh is queued or failed.
        result = {key: None for key in ranked if key in visible}
        if not self.path.exists():
            return result
        try:
            with closing(sqlite3.connect(self.path.resolve().as_uri() + "?mode=ro", uri=True, timeout=0)) as db:
                for key in result:
                    passage = visible[key]
                    row = db.execute("SELECT facts FROM cache WHERE id=? AND content=? AND model=? "
                                     "AND prompt=? AND schema=?", (key, *versions[passage.lang].key(passage))).fetchone()
                    if row:
                        result[key] = json.loads(row[0])
        except (sqlite3.Error, ValueError):
            return dict.fromkeys(result)
        return result

    def annotate(self, visible, versions, ranked, interpret=None, fallback=None, budget=0):
        cached = self.lookup(visible, versions, ranked)
        result = dict.fromkeys(cached)
        if not interpret or not cached:
            return result
        try:
            question = interpret()
        except (OSError, ValueError, RuntimeError):
            return result
        if not isinstance(question, dict):
            return result
        for key, entries in cached.items():
            if entries is None and fallback and budget > 0:
                budget -= 1
                try:
                    entries = fallback(visible[key])
                except (OSError, ValueError, RuntimeError):
                    continue
            if entries is not None:
                result[key] = [f for f in entries if compatible(visible[key], question, f)]
        return result
