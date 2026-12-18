"""Private inputs stay out of public E4 bis replay."""
import json

import pytest

from evals import e4bis as pilot
from evals import e4bis_report as report


def test_blind_jobs_and_nonblocking_preview():
    history = dict(lang="en", notes=[
        ("2020-01-01", "Job cache size is `2`.", "private-query"),
        ("2020-01-02", "Job cache size now uses `3`.", "private-query cache size")])
    job, = pilot.jobs([history])
    assert "private-query" not in job["prompt"] and "2020" not in job["prompt"]
    event, = pilot.replay(history)["events"]
    assert event["pending"] == [[1, 0, "supersedes"]]
    assert set(event["visible"]) == {0, 1}
    assert "private" not in json.dumps(event)


def test_disagreement_and_chain():
    def event(*labels):
        return dict(visible=[0], same_day=[True]*len(labels), pending=[[len(labels), len(labels)-1, "contradicts"]], labels=labels)
    yes = ["replace", "replace", "compatible"]
    histories = [dict(events=[event(yes), event(yes, ["replace", "compatible", "replace"])])]
    s = report.measure(histories, "both")
    assert s["replace"] == 2 and s["new"] == s["prompted"] == 1
    assert s["unscored"] == 1 and not s["typed"] and s["covered"] == 2
    assert report.measure(histories, "majority")["new"] == 2
    assert report.reference(["compatible", "replace", "unclear"], "majority") == "unclear"
    assert report.measure(histories, "qwen")["new"] == 2
    assert report.measure(histories, "gemma")["compatible_flags"] == 1


def test_archive_replay(capsys):
    data = json.loads(pilot.ARCHIVE.read_text())
    report.report(data)
    assert capsys.readouterr().out == (pilot.e4.ROOT / "E4BIS_RESULTS.md").read_text()
    data["histories"][0]["events"][0]["text"] = "private"
    with pytest.raises(ValueError):
        report.validate(data)
