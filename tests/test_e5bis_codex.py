"""Reproduce E5 bis without an account, model or private inputs."""
import json

import pytest

from evals import e5bis_report as report

agent = report.pilot
study = report.p


def test_index_and_historical_snapshot():
    index = json.loads(study.INDEX.read_text())
    topics = agent.incremental(index)
    assert len(topics) == 20
    jobs = agent.routes(index)
    assert len(jobs) == 12
    for task in study.load("_tasks"):
        a, b, c = [jobs[task+"-"+arm] for arm in "ABC"]
        assert a["files"] == b["files"] == c["files"]
        assert len(a["files"]) == 17
        assert report.evidence(b) == report.evidence(c) | set(json.loads(c["payload"]).get("other_ids", []))
    index["rows"].pop()
    with pytest.raises(ValueError):
        agent.verify_index(index)


def test_select_preserves_pins_and_warnings():
    topics = dict(task="relations", **{f"n{i}": "other" for i in range(6)})
    entries = [dict(id="neutral:"+k, status="active") for k in topics if k.startswith("n")]
    entries[2]["pinned"] = True
    entries[3]["status"] = "disputed"
    raw = json.dumps(dict(entries=entries))
    assert agent.select(raw, topics, "task") == raw
    topics["n4"] = "relations"
    selected = json.loads(agent.select(raw, topics, "task"))
    assert selected["entries"] == entries[:5] and selected["other_ids"] == ["neutral:n5"]


def test_archive_replay(capsys):
    rows = json.loads(study.ARCHIVE.read_text())
    index = json.loads(study.INDEX.read_text())
    report.report(rows, index)
    assert capsys.readouterr().out == (study.ROOT / "E5BIS_RESULTS.md").read_text()
    rows[0]["fingerprint"] = "changed"
    with pytest.raises(ValueError, match="Unexpected"):
        report.evaluate(rows, index)
