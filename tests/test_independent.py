"""Offline checks for independent bilingual extraction."""
import json

import pytest

from evals import independent as exp
from evals import independent_report as report
from evals import properties as p


def test_separation_and_reuse():
    jobs = {j["id"]: j for j in exp.jobs()}
    assert len(jobs) == len(exp.jobs()) == 128
    assert len(list(exp.cases())) == 64
    for c in exp.cases():
        lang = c["lang"]
        prefix = c["topic"] + "-" + lang + "-"
        for part, other in (("question", "passage"), ("passage", "question")):
            side = "shared" if part == "question" else c["side"]
            job = jobs[prefix + side + "-" + part]
            assert job["prompt"].endswith(c[part])
            assert c[other] not in job["prompt"]
            assert job["contract"] == lang + "-" + part
            assert set(exp.schema(lang, part)["properties"]) == set(exp.FIELDS[part])
        if c["topic"] in report.NEW:
            assert c["requested_unit"] == c["observed_unit"]
            assert (c["requested_property"] == c["observed_property"]) == (c["side"] == "positive")
            assert c["span"] in c["passage"]
        else:
            assert prefix + c["side"] + "-structured" not in jobs


def test_oracle_and_broken_question():
    calls = {}
    for c in exp.cases():
        prefix = c["topic"] + "-" + c["lang"] + "-"
        key = prefix + c["side"] + "-"
        fields = {k: p.labels(c["lang"])[c[k]] if k.endswith("property") else c[k] for k in p.KEYS}
        fields["quote"] = c["span"]
        calls[key + "base"] = dict(response=json.dumps(dict(answerable=c["side"] == "positive", quote=c["span"])))
        calls[key + "structured"] = dict(response=json.dumps(fields))
        for part, keys in exp.FIELDS.items():
            name = prefix + "shared-question" if part == "question" else key + "passage"
            call = dict(response=json.dumps({k: fields[k] for k in keys}))
            assert calls.setdefault(name, call) == call
    rows = report.evaluate(calls)
    assert len(rows) == 320
    assert all(r["valid"] and r["accepted"] == (r["side"] == "positive") for r in rows)
    calls["13-fr-shared-question"]["response"] = "{}"
    invalid = [r for r in report.evaluate(calls) if not r["valid"]]
    assert len(invalid) == 4
    assert all(not r["accepted"] and r["policy"] in ("question-only", "split") for r in invalid)


def test_cost_shared_and_cold():
    calls = {key: dict(id=key, input_tokens=2, output_tokens=4, seconds=1, stop="stop")
             for key in ("01-en-shared-question", "01-en-positive-passage", "01-en-negative-passage")}
    assert report.cost(calls, {"01"}, "en", "split") == [3, 0, 6, 3, 4, 12, 6, 8, 3, 1.5, 2]


def test_replay_and_refuse_mixed_inputs(capsys):
    data = json.loads(report.ARCHIVE.read_text())
    report.report(data)
    assert capsys.readouterr().out == (p.ROOT / "INDEPENDENT_RESULTS.md").read_text()
    data["rows"].append(data["rows"][0])
    with pytest.raises(ValueError, match="duplicate"):
        report.validate(data)
    data["settings"]["data"] = "stale"
    with pytest.raises(ValueError, match="Inputs"):
        report.validate(data)
