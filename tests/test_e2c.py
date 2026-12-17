"""Offline evaluation checks, including negative cases and privacy guards."""
import json

import pytest

from evals.e2c import ROOT, changes, evaluate, expansion, metrics, ranks, run, synthetic
from evals.e2c_report import validate


def test_archived_candidates_and_input_integrity():
    docs, queries = synthetic()
    assert len(docs) == 24 and len(queries) == 60
    assert sum(t[0] is None for t in queries) == 12
    for name in ("minilm", "gemma"):
        data = json.loads((ROOT / f"e2c-{name}.json").read_text())
        validate(data)
        assert not any("text" in r or "query" in r for r in data["rows"])
        if name == "gemma":
            assert "history" not in data
        else:
            assert set(data["history"]) == {"scores", "queries", "notes"}
        data["rows"][0]["orders"]["dense"] = ["bogus"]
        with pytest.raises(ValueError, match="ordering"):
            validate(data)


def test_aliases_are_whole_phrase_and_not_recursive():
    # The frozen E2c baseline indexes ASCII runs of at least three characters.
    assert "vision" in expansion("TV")[1]
    assert not expansion("TVs")[1]
    assert "tv" not in expansion("TÉLÉVISION")[1]
    assert "restore" in expansion("recover")[1]
    assert not expansion("recovered")[1]


def test_fallback_thresholds_and_ties():
    ranked = ranks({}, {}, {"z": 0.4, "a": 0.4, "b": 0.39})
    assert ranked["fallback"] == ranked["dense"] == ["a", "z"]
    assert ranked["dense50"] == []
    assert ranked["dense30"] == ["a", "z", "b"]
    assert ranks({}, {"c": 0.01}, {"x": 1})["fallback"] == ["c"]


def test_negative_and_paired_denominators():
    rows = [dict(gold="a", orders={"lexical": [], "dense": ["b", "a"]}),
            dict(gold="c", orders={"lexical": ["c"], "dense": []}),
            dict(gold=None, orders={"lexical": [], "dense": ["d"]})]
    assert metrics(rows, "dense") == dict(top1=0, top3=1, mrr=0.25, fp=1)
    assert changes(rows, "dense") == dict(gains=1, losses=1)


def test_private_data_never_sent_to_ollama():
    with pytest.raises(ValueError, match="in-process"):
        run(None, private="private.txt", ollama=True)


def test_scope_applies_to_every_arm():
    class Vector:
        def __matmul__(self, _):
            return self

        def max(self):
            return 0.9

        @property
        def T(self):
            return self

    class Encoder:
        def encode(self, text):
            assert "outside" not in text
            return Vector()

    docs = dict(a="gateway", b="gateway outside", c="gateway shared")
    scopes = dict(a="project:test", b="project:other", c="shared")
    rows, _ = evaluate(Encoder(), docs, [("a", "test", "historical", "gateway")], scopes)
    assert all(set(ids) == {"a", "c"} for ids in rows[0]["orders"].values())
