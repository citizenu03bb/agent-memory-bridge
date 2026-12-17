"""Frozen ranking and abstention checks, without local inference."""
import json

import pytest

from evals import rrf, rrf_report


def test_rrf_depth_ties_and_single_source():
    assert rrf.fusion([], []) == []
    assert rrf.fusion([], ["a", "b"]) == ["a", "b"]
    assert rrf.fusion(["a", "b"], ["b", "a"]) == ["b", "a"]
    assert rrf.fusion(["a", "b"], ["c", "b"]) == ["b", "c", "a"]
    assert rrf.fusion(["a", "b"], ["c", "b"], depth=1) == ["c", "a"]
    assert rrf.fusion(["a", "b"], ["c", "d", "e", "f", "g", "b"], k=1)[0] == "c"
    assert rrf.fusion(["a", "b"], ["c", "d", "e", "f", "g", "b"], k=60)[0] == "b"


def test_abstention_independent_of_gold_and_lexical_agreement():
    docs = {"a": "package cache", "b": "nightly backup"}
    rows = rrf.examples(docs, [(None, "en", "missing_detail", "how many backup copies"),
                              ("b", "en", "query", "how many backup copies")],
                       [{"a": 0.1, "b": 0.6}] * 2)
    for row in rows:
        assert row["orders"]["rrf60"][0] == "b"
        assert rrf.decision(row, "margin", 0.5)
        assert not rrf.decision(row, "guarded", 0.5)
    docs["b"] += " 12 copies"
    numeric = rrf.examples(docs, [("b", "fr", "query", "combien de copies")],
                           [{"a": 0.1, "b": 0.6}])[0]
    assert rrf.decision(numeric, "guarded", 0.5)


@pytest.mark.parametrize("scores", [{}, {"a": 1}, {"a": 0.6, "b": 0.6}, {"a": 0.1, "b": 0.7}])
def test_relative_margin_requires_unique_dense_winner(scores):
    docs = {"a": "cache backup", "b": "nightly"}
    row = rrf.examples(docs, [("a", "en", "query", "cache")], [scores])[0]
    assert not rrf.decision(row, "margin", 0)
    assert not rrf.decision(row, "guarded", 0)


def test_archive_replay_and_privacy(capsys):
    data = json.loads(rrf.ARCHIVE.read_text())
    assert set(data["history"]) == {"positives", "negatives", "rankings", "gates"}
    assert data["history"]["positives"] == 20
    assert len(data["matrix"]) == 36
    for result in data["history"]["rankings"].values():
        assert all(isinstance(value, (int, float)) for value in result.values())
    for result in data["history"]["gates"].values():
        assert all(isinstance(value, int) for value in result.values())
    rrf_report.report(data)
    assert capsys.readouterr().out == (rrf.ROOT / "RRF_RESULTS.md").read_text()
    data["cutoffs"]["margin"] = -1
    with pytest.raises(ValueError, match="Thresholds"):
        rrf_report.summarize(data)


def test_fresh_set_cannot_change_calibration():
    data = json.loads(rrf.ARCHIVE.read_text())
    for scores in data["matrix"]:
        scores.update(dict.fromkeys(scores, 0.1))
    groups, rows = rrf_report.summarize(data)
    assert len(rows) == 36
    assert groups["Fresh"]["gates"]["margin"]["abstained"] == 12
    assert not rrf_report.passed(groups["Fresh"], "margin")
    assert groups["Calibration"]["gates"]["margin"]["fp"] <= 1
