"""Offline sampling, prompt and privacy checks."""
import json

import pytest

from evals import e3cd as pilot
from evals import e3cd_report as report
from evals import wild_sample as wild


def test_unlabeled_agreement():
    assert report.agreement([True, True, False, False, None], [True, False, True, False, True]) == [1, 1, 1, 1, 1]
    with pytest.raises(ValueError):
        report.agreement([], [True])


def test_candidate_minimization():
    text = "What does this word mean?"
    turn = dict(content=text, language="English", role="user", toxic=False, redacted=False)
    record = dict(language="English", toxic=False, redacted=False, conversation=[turn, {}])
    assert wild.candidate(record, "English") == text
    assert wild.candidate(record, "French") is None
    for changes in (dict(toxic=True), dict(redacted=True), dict(role="assistant"),
                    dict(content="How do I visit https://example.com?"), dict(content="My phone number is 12345?")):
        assert wild.candidate(dict(record, conversation=[dict(turn, **changes)]), "English") is None


def test_frozen_prompt_and_privacy(tmp_path):
    for lang in ("fr", "en"):
        (tmp_path / f"wild-{lang}.txt").write_text("\n".join(f"{lang} item {i}?" for i in range(50)))
    rows = pilot.sample(tmp_path, "wild")
    assert len(rows) == 100
    for r, job in zip(rows, pilot.jobs(rows, "wild")):
        assert job["prompt"] == pilot.PROMPTS[r["id"][:2]] + "\nQuestion: " + r["text"]
        assert "label" not in r
    assert pilot.PROMPTS["en"] == pilot.e3.TASKS["clariq"]


def test_e3cd_archive(capsys):
    data = json.loads(pilot.ARCHIVE.read_text())
    report.report(data)
    assert capsys.readouterr().out == (pilot.e3.ROOT / "E3CD_RESULTS.md").read_text()
    assert all(set(r) == {"rule", "id"} for r in data["wild"]["items"])
    for model in report.MODELS:
        assert set(data["wild"][model]) == {"settings", "answers", "usage"}
    data["wild"]["Gemma"]["answers"].pop("fr01")
    with pytest.raises(ValueError, match="answer archive"):
        report.validate(data)
