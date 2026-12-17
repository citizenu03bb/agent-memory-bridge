"""Model-free checks for the question abstention experiment."""
import json

import pytest

from evals import temporal_rule as pilot
from evals import temporal_rule_report as report


def test_rule_only_intervention_and_pairing():
    jobs = {j["id"]: j for j in pilot.jobs()}
    controls = {j["id"]: j for j in pilot.g.jobs()}
    assert len(jobs) == len(pilot.jobs()) == len({j["prompt"] for j in jobs.values()}) == 128
    assert len({c["question"] for c in pilot.cases()}) == 112
    for c in pilot.cases():
        key = c["id"] + "-gloss"
        if c["cohort"] == "prior":
            assert key not in jobs
            control = controls[key]
        else:
            control = jobs[key]
        treatment = jobs[c["id"] + "-rule"]
        assert control["contract"] == treatment["contract"] == c["lang"] + "-question"
        assert control["prompt"].endswith("Question: " + c["question"])
        assert treatment["prompt"] == control["prompt"].replace(
            "Question: ", pilot.RULE[c["lang"]] + "Question: ")
    for lang in pilot.RULE:
        fresh = [c for c in pilot.cases() if c["cohort"] == "fresh" and c["lang"] == lang]
        assert len(fresh) == 8
        assert {c["prop"] for c in fresh} == {*pilot.g.t.TEMPLATES, "unknown"}
        for clear, unclear in zip(fresh[::2], fresh[1::2]):
            assert clear["unit"] == unclear["unit"] and clear["topic"] == unclear["topic"]
            assert clear["prop"] != "unknown" and unclear["prop"] == "unknown"


def test_gate_requires_correct_pairs_and_no_specific_loss():
    pairs = [(dict(c, exact=c["prop"] != "unknown"), dict(c, exact=True))
             for c in pilot.cases() if c["lang"] == "fr"]
    assert report.metrics(pairs) == [0, 4, 0, "PASS"]
    pairs[0][1]["exact"] = False
    assert report.metrics(pairs) == [0, 4, 1, "FAIL"]
    pairs[0][1]["exact"] = True
    pairs[-1][1]["exact"] = False
    assert report.metrics(pairs) == [0, 3, 0, "PASS"]
    pairs[-3][1]["exact"] = False
    assert report.metrics(pairs) == [0, 2, 0, "FAIL"]


def test_replay_rule_report(capsys):
    data = json.loads(report.ARCHIVE.read_text())
    assert len(report.evaluate(data)) == 112
    report.report(data)
    assert capsys.readouterr().out == (pilot.p.ROOT / "TEMPORAL_RULE_RESULTS.md").read_text()
    data["rows"].append(data["rows"][0])
    with pytest.raises(ValueError, match="duplicate"):
        report.evaluate(data)
    data["settings"]["glossary"] = "stale"
    with pytest.raises(ValueError, match="inputs"):
        report.evaluate(data)
