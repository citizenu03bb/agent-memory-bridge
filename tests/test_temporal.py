"""Offline checks for matched temporal questions."""
from collections import Counter
import json

import pytest

from evals import temporal as t
from evals import temporal_report as report


def test_design_and_prompt_parity():
    cases = list(t.cases())
    jobs = {j["id"]: j for j in t.jobs()}
    assert len(cases) == len(jobs) == len({j["prompt"] for j in jobs.values()}) == 72
    assert len(Counter((c["lang"], c["style"], c["process"], c["prop"]) for c in cases)) == 72
    old = {j["contract"]: j["prompt"].split("Question: ")[0] for j in t.split.jobs()
           if j["id"].endswith("-question")}
    for en, fr in zip(cases[::2], cases[1::2]):
        assert en["lang"] == "en" and fr["lang"] == "fr"
        assert en["id"][:-2] == fr["id"][:-2]
        for c in (en, fr):
            key = c["lang"] + "-question"
            assert jobs[c["id"]]["prompt"] == old[key] + "Question: " + c["question"]
            assert c["unit"] in c["question"].replace("?", "").split()
            assert c["question"] not in [x["question"] for x in t.split.cases()]


def scored(case, prop, unit):
    fields = dict(requested_property=t.p.labels(case["lang"])[prop], requested_unit=unit)
    return report.score(case, {"response": json.dumps(fields)})


def test_scoring_and_gate():
    cases = [c for c in t.cases() if c["lang"] == "fr"]
    rows = [scored(c, c["prop"], c["unit"]) for c in cases]
    assert report.summary(rows) == [12, 0, "PASS"]
    rows[0] = scored(cases[0], "duration", "h")
    assert rows[0]["valid"] and not rows[0]["exact"]
    assert report.summary(rows) == [11, 0, "PASS"]
    for i in range(3):
        rows[i] = scored(cases[i], "interval", cases[i]["unit"])
    assert report.summary(rows) == [11, 1, "FAIL"]
    for raw in ("null", "{}", "bad", '{"requested_property":"duration","requested_unit":"s"}'):
        assert not report.score(cases[0], dict(response=raw))["valid"]


def test_temporal_replay(capsys):
    data = json.loads(report.ARCHIVE.read_text())
    fresh, old = report.evaluate(data)
    assert len(fresh) == 72 and len(old) == 12
    report.report(data)
    assert capsys.readouterr().out == (t.p.ROOT / "TEMPORAL_RESULTS.md").read_text()
    data["rows"].append(data["rows"][0])
    with pytest.raises(ValueError, match="duplicate"):
        report.evaluate(data)
    data["jobs"][0]["prompt"] += "!"
    with pytest.raises(ValueError, match="prompts"):
        report.evaluate(data)
