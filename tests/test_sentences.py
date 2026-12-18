"""Model-free isolation and replay checks."""
import json

import pytest

from evals import sentences as pilot
from evals import sentences_report as report


def test_only_passage_length_changes():
    frozen = {job["id"]: job for job in pilot.m.jobs()}
    fresh = {job["id"]: job for job in pilot.jobs()}
    assert len(fresh) == len(pilot.jobs()) == 60 and not frozen.keys() & fresh.keys()
    jobs = {**frozen, **fresh}
    for c in pilot.cases():
        key = c["topic"] + "-" + c["lang"] + "-"
        doc = key + c["side"] + "-"
        whole = jobs[doc + "passage"]
        assert whole["prompt"].endswith(c["passage"])
        assert c["question"] not in whole["prompt"]
        assert jobs[key + "shared-question"]["prompt"].endswith(c["question"])
        for i, sentence in enumerate(pilot.split(c["passage"])):
            assert jobs[doc + str(i)]["prompt"] == whole["prompt"].removesuffix(c["passage"]) + sentence
            assert jobs[doc + str(i)]["contract"] == whole["contract"]
        if c["topic"] not in pilot.ENTITIES:
            assert {pilot.previous.fact_key(t) for t in report.targets(c)} == pilot.previous.gold(c)


def test_same_number_different_entities_and_order():
    cases = [c for c in pilot.cases() if c["topic"] == "05" and c["lang"] == "en"]
    calls = {}
    for c in cases:
        fields = list(report.targets(c))
        assert fields[0]["value"] == fields[1]["value"]
        calls["05-en-" + c["side"] + "-passage"] = {"facts": fields[::-1]}
        for i, field in enumerate(fields):
            calls[f"05-en-{c['side']}-{i}"] = {"facts": [field]}
    calls["05-en-shared-question"] = dict(requested_property="height", requested_unit="px", entity="Vega")
    calls = {k: dict(response=json.dumps(v), input_tokens=1, output_tokens=1, seconds=0.1, stop="stop")
             for k, v in calls.items()}
    for split in (True, False):
        score = report.measure(cases, calls, split)
        assert score["pairs"] == 1 and score["exact"] == 4 and score["false"] == 0
        assert score["entity"] == (4 if split else 0)
    calls["05-en-negative-0"]["response"] = "invalid"
    assert report.measure(cases, calls, True)["pairs"] == 0


def test_exact_replay(capsys):
    data = json.loads(pilot.ARCHIVE.read_text())
    report.report(data)
    assert capsys.readouterr().out == (pilot.m.p.ROOT / "SENTENCES_RESULTS.md").read_text()
    data["rows"].pop()
    with pytest.raises(ValueError, match="Missing"):
        report.validated(data)
    data["jobs"][0]["prompt"] += "!"
    with pytest.raises(ValueError, match="Unexpected"):
        report.validated(data)
