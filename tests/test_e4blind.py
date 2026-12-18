"""Public replay with no private claims or inference."""
import json
import shutil

import pytest

from evals import e4blind as pilot
from evals import e4blind_report as report


def test_kappa_and_degenerate_margin():
    votes = {"x": ["replace", "replace"], "y": ["compatible", "replace"],
             "z": ["compatible", "compatible"]}
    _, same, kappa = report.agreement(votes)
    assert same == 2 and kappa == pytest.approx(0.4)
    assert report.agreement({"x": votes["x"]})[2] is None


def test_freeze_and_disputed_subset(tmp_path):
    folder = tmp_path / "blind"
    shutil.copytree(pilot.PUBLIC, folder)
    keys = [f"P{i:02}" for i in range(1, 25)]
    initial = report.ballots(folder, False, keys)
    disputed = [k for k, (a, b) in initial.items() if a != b]
    assert len(disputed) == 3
    assert set(report.ballots(folder, True, disputed)) == set(disputed)
    with pytest.raises(ValueError, match="Missing"):
        report.ballots(folder, True, keys)
    with (folder / "A.json").open("a") as f:
        f.write(" ")
    with pytest.raises(ValueError, match="Changed"):
        report.ballots(folder, False, keys)


def test_no_prior_vote_leakage():
    rows = json.loads(pilot.e4bis.ARCHIVE.read_text())["histories"]
    mapping = pilot.order([{"notes": [None]*(1+len(h["events"]))} for h in rows])
    votes = report.ballots(pilot.PUBLIC, False, mapping)
    first = report.rescore(rows, mapping, votes)
    for h in rows:
        for event in h["events"]:
            event["labels"] = []
    assert first == report.rescore(rows, mapping, votes)
    assert first["scored"] == 21 and first["new"] == 5


def test_report(capsys):
    report.report()
    assert capsys.readouterr().out == (pilot.ROOT / "E4BLIND_RESULTS.md").read_text()
