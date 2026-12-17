"""Model-free checks for independent binary gating and offline replay."""
import json

import pytest

from evals import temporal_binary as pilot
from evals import temporal_binary_report as report


def test_gate_inputs():
    jobs = {j["id"]: j for j in pilot.jobs()}
    assert len(jobs) == len(pilot.jobs()) == len({j["prompt"] for j in jobs.values()}) == 112
    assert pilot.SCHEMA["required"] == ["identifiable"]
    for case in pilot.rule.cases():
        job = jobs[case["id"]]
        assert job["contract"] == "binary"
        assert job["prompt"].endswith(pilot.TASK[case["lang"]] + "Question: " + case["question"])
        assert "requested_property" not in job["prompt"]
        assert "requested_unit" not in job["prompt"]


def test_strict_decoding():
    assert report.decode('{"identifiable":true}') is True
    assert report.decode('{"identifiable":false}') is False
    for raw in ('{"identifiable":0}', '{"identifiable":"false"}', 'false', '{}', 'invalid',
                '{"identifiable":false,"extra":1}'):
        assert report.decode(raw) is None


def test_conditional_replay_and_invalid_decisions():
    cost = dict(input_tokens=2, output_tokens=1, seconds=0.5)
    rows = []
    for c in pilot.rule.cases():
        if c["lang"] == "en":
            specific = c["prop"] != "unknown"
            rows.append(dict(specific=specific, decision=specific, cohort=c["cohort"], topic=c.get("topic"),
                             gate=cost, rule=dict(**cost, valid=True, exact=specific, pred="duration")))
    assert report.metrics(rows) == [48, 8, 0, 100, 4, "PASS"]
    assert report.replay(rows, "rule") == [48, 48, 0, 0, 0, 8, 0]
    assert report.costs(rows, "rule") == [56, 48, 112, 112, 208, 96, 56, 56, 104, 48, 28, 28, 52, 24]
    rows[0]["decision"] = False
    rows[-1]["decision"] = None
    assert report.metrics(rows) == [47, 7, 1, 92.71, 3, "FAIL"]
    assert report.replay(rows, "rule")[2] == 1
    rows[0]["rule"]["exact"] = False
    assert report.replay(rows, "rule")[2:4] == [0, 1]


def test_replay_binary(capsys):
    data = json.loads(report.ARCHIVE.read_text())
    assert len(report.evaluate(data)) == 112
    report.report(data)
    assert capsys.readouterr().out == (pilot.rule.p.ROOT / "TEMPORAL_BINARY_RESULTS.md").read_text()
    data["rows"].pop()
    with pytest.raises(ValueError, match="Missing"):
        report.evaluate(data)
    data["settings"]["rule_archive"] = "stale"
    with pytest.raises(ValueError, match="inputs"):
        report.evaluate(data)
