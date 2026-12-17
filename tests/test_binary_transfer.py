"""Model-free checks for frozen screening, evaluation isolation and transfer."""
import csv
import json
from collections import Counter

import pytest

from evals import transfer as t
from evals import transfer_report as report


def test_screen_thresholds():
    def model(n):
        return [dict(lang=lang, specific=target, decision=target if i < n else not target)
                for lang in ("fr", "en") for target in (True, False) for i in range(100)]

    rows = dict(Qwen=model(75), Gemma=model(80), Ministral=model(70))
    assert t.screen.eligible(rows)
    rows["Ministral"] = model(69)
    assert not t.screen.eligible(rows)
    rows["Ministral"] = model(100)
    for r in rows["Ministral"][:21]:
        r["decision"] = None
    assert not t.screen.eligible(rows)


def test_archive_uses_original_inputs(capsys):
    data = json.loads(t.study.SCREEN.read_text())
    rows = t.screen.evaluate(data)
    assert len(rows["Ministral"]) == 112
    for a, b in zip(rows["Qwen"], rows["Ministral"], strict=True):
        assert a["id"] == b["gate"]["id"]
        assert a["rule"] == b["rule"] and a["gloss"] == b["gloss"]
    t.screen.report(data)
    assert capsys.readouterr().out == (t.study.p.ROOT / "MINISTRAL_RESULTS.md").read_text()
    data["jobs"][0]["prompt"] += "!"
    with pytest.raises(ValueError, match="inputs"):
        t.screen.evaluate(data)


def test_parallel_cases_and_prompts():
    jobs = {j["id"]: j for j in t.jobs()}
    old = set(j["prompt"] for j in t.study.qwen.pilot.jobs())
    prefixes = {s.split("Question: ")[0] for s in old}
    assert len(prefixes) == 2
    assert len(jobs) == len(t.jobs()) == len({j["prompt"] for j in jobs.values()}) == 96
    with t.DATA.open(encoding="utf-8") as f:
        records = list(csv.DictReader(f, delimiter="\t"))
    assert len(records) == 24
    assert all(r["property"] != r["alternative"] for r in records)
    for lang in ("en", "fr"):
        cases = [c for c in t.cases() if c["lang"] == lang]
        assert len(cases) == 48
        counts = Counter((c["kind"], c["prop"], c["specific"]) for c in cases)
        assert len(counts) == 16 and set(counts.values()) == {3}
        for c in cases:
            prompt = jobs[c["id"]]["prompt"]
            assert prompt not in old
            assert prompt.split("Question: ")[0] in prefixes
            assert prompt.endswith(t.study.qwen.pilot.TASK[lang] + "Question: " + c["question"])


def test_invalids_and_pairs():
    rows = [dict(c, decision=c["specific"]) for c in t.cases() if c["lang"] == "en"]
    assert report.metrics(rows) == [24, 24, 12, 12, 0, 100, 24, "PASS"]
    rows[0]["decision"] = None
    rows[1]["decision"] = True
    assert report.metrics(rows) == [23, 23, 11, 12, 1, 95.83, 23, "PASS"]
    rows[2]["decision"] = False
    assert report.metrics(rows)[-1] == "FAIL"
    for r in rows:
        r["decision"] = True
    assert report.metrics(rows)[5:] == [50, 0, "FAIL"]


def test_replay_transfer(capsys):
    data = json.loads(t.ARCHIVE.read_text())
    report.report(data)
    assert capsys.readouterr().out == (t.study.p.ROOT / "TRANSFER_RESULTS.md").read_text()
    data["Gemma"]["rows"].pop()
    with pytest.raises(ValueError, match="Missing"):
        report.evaluate(data)
    del data["Gemma"]
    with pytest.raises(ValueError, match="model set"):
        report.evaluate(data)
