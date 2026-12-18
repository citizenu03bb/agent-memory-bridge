"""Model-free checks for E5."""
import json

import pytest

from evals import e5
from evals import e5_report as report


def test_shortlist_preserves_warnings_pins_misses_and_fallback():
    entries = [dict(id=k, status="active", excerpt=k) for k in "abcdef"]
    entries[2]["pinned"] = True
    entries[3]["status"] = "disputed"
    entries[4]["status"] = "superseded"
    raw = json.dumps(dict(entries=entries))
    hits = {k: [] for k in "abcde"}
    assert e5.shortlist(raw, hits) == raw
    hits["a"] = [dict(value=1)]
    data = json.loads(e5.shortlist(raw, hits))
    assert data["other_ids"] == ["b"]
    assert data["entries"] == [x for x in entries if x["id"] != "b"]


def test_evidence_and_followup_limits():
    job = dict(gold=["neutral:m01"], reads={"neutral:m01": "actual evidence"})
    tail = json.dumps(dict(entries=[], other_ids=job["gold"]))
    assert report.evidence(job, [tail]) == job["gold"]
    assert not report.evidence(job, [tail, "neutral:m01\nactual evidence"])
    job["gold"].append("neutral:m02")
    marker = "[memory-status] " + json.dumps(dict(conflicts=[job["gold"]]))
    assert not report.evidence(job, [marker])
    _, schema = e5.request([tail], 2)
    for act, ids in (("read", []), ("yes", ["neutral:m02"])):
        row = dict(stop="stop", response=json.dumps(dict(action=act, sources=ids)))
        assert e5.decision(row, schema) is None


def test_paired_costs_exclude_quality_losses():
    rows = {("1", "A"): dict(exact=True, tokens=50), ("1", "B"): dict(exact=True, tokens=25),
            ("2", "A"): dict(exact=True, tokens=50), ("2", "B"): dict(exact=False, tokens=1)}
    assert report.paired(rows, ["1", "2"], "A", "B") == ["A→B", 0, 1, 1, 50, 25, 25, "50.0%"]


def test_real_cli_and_archive(capsys):
    data = json.loads(e5.ARCHIVE.read_text())
    jobs, costs = e5.routes()
    assert len(jobs) == 12
    assert [costs["en-"+phase]["count"] for phase in ("build", "insert", "warm")] == [31, 1, 0]
    e5.check(data["header"], jobs, dict(e5.settings(), ollama=data["header"]["settings"]["ollama"]))
    report.report(data)
    assert capsys.readouterr().out == (e5.ROOT / "E5_RESULTS.md").read_text()
    data["calls"][0]["fingerprint"] = "changed"
    with pytest.raises(ValueError, match="mismatched"):
        report.evaluate(data)
