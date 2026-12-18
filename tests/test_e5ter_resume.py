"""Only score archived measurements in CI. Never execute agent patches here."""
import json

import pytest

from evals import e5ter_report as report

p = report.p


def test_replay_and_integrity(capsys):
    data = json.loads(p.ARCHIVE.read_text())
    report.report(data)
    assert capsys.readouterr().out == (p.ROOT / "E5TER_RESULTS.md").read_text()
    patches = json.loads(report.verify.PATCHES.read_text())
    patches["scope-A"] += "changed"
    with pytest.raises(ValueError, match="patch"):
        report.evaluate(data, patches)


def test_controlled_routes_and_no_missing_critical_notes():
    topics = p.topics(json.loads(p.INDEX.read_text()))
    for task, cfg in p.TASKS.items():
        routes = report.w.routes(task, topics)
        assert len({tuple(files.items()) for files in routes.values()}) == 3
        for files in routes.values():
            payload = files["handoff.txt"] + files["validation.txt"]
            for key in cfg["gold"]:
                assert p.notes(task)[key] in payload


def test_failed_checks_excluded_from_comparison():
    data = json.loads(p.ARCHIVE.read_text())
    data["rows"][0]["passing"] = False
    results = report.evaluate(data, json.loads(report.verify.PATCHES.read_text()))
    assert not results["scope-A"]["success"]
    assert report.paired(results, "A", "B")[1] == 1
    assert report.paired(results, "B", "C")[1] == 2
