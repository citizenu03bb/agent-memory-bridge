"""Model-free tests for external-label diagnostics."""
import json

import pytest

from evals import e3
from evals import e3_report as report


def test_strict_external_decisions():
    assert report.decode('{"positive":false}') is False
    assert report.decode('{"positive":true}') is True
    for raw in ('{"positive":0}', '{"positive":true,"other":1}', "false", "invalid"):
        assert report.decode(raw) is None
    assert report.metrics([True, False, True, False], [True, None, False, True]) == [2, 2, 1, 0, 1, 1, 1, 50, 0, 25]
    assert report.metrics([True, False, False], [True]*3)[-1] == 50
    assert report.paired([True]*5, [True]*5, [False]*5) == [0, 5, 0, 0, "0.0625"]
    assert report.paired([True], [False], [False])[-1] == "1"


def test_duplicate_exclusion_and_label_isolation(monkeypatch):
    records = [(str(i), f"question {i}", i % 2) for i in range(102)]
    records.extend([("dup", "  QUESTION   0", 1), ("dup2", "question 1", 1)])
    monkeypatch.setattr(e3, "records", lambda *_: iter(records))
    sample = e3.sample(None, "temp")
    assert len(sample) == 100 and not any(r["id"] in {"0", "dup", "dup2"} for r in sample)
    assert e3.jobs(sample, "temp") == e3.jobs([dict(r, label=99, rule=None) for r in sample], "temp")
    assert e3.heuristic("temp", "Who is the president?")
    assert not e3.heuristic("temp", "Who is the president in 1980?")


def test_archive_replay(capsys):
    data = json.loads(e3.ARCHIVE.read_text())
    report.report(data)
    assert capsys.readouterr().out == (e3.ROOT / "E3_RESULTS.md").read_text()
    for group in data.values():
        assert all(set(r) == {"label", "rule", "id"} for r in group["items"])
        assert all("jobs" not in group[name] for name in report.MODELS)
    data["clariq"]["Qwen"]["rows"].pop()
    with pytest.raises(ValueError, match="Incomplete"):
        report.validate(data)
