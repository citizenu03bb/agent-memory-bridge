"""Answerability harness checks. No personal store or local model access."""
import json

import pytest

from evals import answerability as pilot
from evals import answerability_report as report


def test_matched_questions_have_opposite_labels_and_no_prompt_leakage():
    items = list(pilot.cases())
    assert len(items) == len({c["id"] for c in items}) == 60
    assert sum(c["original"] for c in items) == 36
    assert sum(bool(c["span"]) for c in items) == 24
    matched = {}
    prompts = {j["id"]: j["prompt"] for j in pilot.jobs()}
    for c in items:
        assert prompts[c["id"]] == pilot.INSTRUCTION + "Passage: " + c["passage"] + "\nQuestion: " + c["question"]
        if c["span"]:
            assert c["span"] in c["passage"]
        if c["kind"] != "unrelated":
            matched.setdefault(c["question"], []).append(c)
    assert len(matched) == 24
    for a, b in matched.values():
        assert a["passage"] != b["passage"]
        assert bool(a["span"]) != bool(b["span"])


def test_quote_is_not_sufficient_to_prove_support():
    item = dict(passage="Every 30 minutes the index is rebuilt.", span="30 minutes")
    def check(quote):
        return report.judge(item, json.dumps(dict(answerable=True, quote=quote)))
    assert check("Every 30  MINUTES")["contains"]
    assert check("the index")["copied"] and not check("the index")["contains"]
    assert check("every 60 minutes")["raw"] and not check("every 60 minutes")["copied"]
    assert not check("")["copied"]
    item["span"] = None
    assert check("30 minutes")["copied"] and not check("30 minutes")["contains"]


@pytest.mark.parametrize("raw", ['{}', 'null', 'true', 'invalid', '{"answerable":1,"quote":"ok"}',
                                 '{"answerable":true,"quote":"ok","extra":0}'])
def test_invalid_outputs_fail_closed(raw):
    result = report.judge(dict(passage="ok", span="ok"), raw)
    assert not result["valid"] and not result["raw"] and not result["copied"]


def test_pair_and_gate_require_evidence_on_both_passages():
    items = list(pilot.cases())
    def scored(mode):
        rows = []
        for c in items:
            yes = bool(c["span"]) if mode == "oracle" else mode == "yes"
            answer = dict(answerable=yes, quote=c["passage"] if yes else "")
            rows.append({**c, **report.judge(c, json.dumps(answer))})
        return rows
    perfect = scored("oracle")
    assert report.pairs(perfect, "copied") == (24, 12) and report.passes(perfect)
    for constant in ("yes", "no"):
        rows = scored(constant)
        assert report.pairs(rows, "copied") == (0, 0) and not report.passes(rows)
    next(r for r in perfect if r["span"])["contains"] = False
    assert not report.passes(perfect)


def test_replay_rejects_missing_or_duplicate_calls():
    jobs = pilot.jobs()
    settings = dict(inputs={p.name: pilot.e2c.sha(p) for p in (pilot.DATA, pilot.rrf.DATA, pilot.rrf.ARCHIVE)},
                    schema=pilot.SCHEMA)
    row = dict(id=jobs[0]["id"], model=pilot.MODELS[0], response="{}")
    sample = dict(settings=settings, jobs=jobs, rows=[row], fingerprint=pilot.signature(jobs, settings))
    with pytest.raises(ValueError, match="Missing"):
        report.evaluate(sample)
    sample["rows"].append(row)
    with pytest.raises(ValueError, match="duplicate"):
        report.evaluate(sample)


def test_frozen_answerability_report(capsys):
    data = json.loads(report.ARCHIVE.read_text())
    rows = report.evaluate(data)
    assert len(rows) == 180
    assert len(data["jobs"]) == 60
    assert all(r["valid"] for r in rows)
    report.report(data, rows)
    assert capsys.readouterr().out == (pilot.ROOT / "ANSWERABILITY_RESULTS.md").read_text()
