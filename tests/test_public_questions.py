"""Offline agreement, privacy and frozen-prompt checks."""
import json

import pytest

from evals import public_questions as p
from evals import public_report as r


def test_separate_prompts():
    lines = [f"example {i}?" for i in range(16)]
    blind = p.inputs(lines, True)
    gates = p.inputs(lines, False)
    assert {job["id"] for job in gates} == set(r.IDS)
    for a, b in zip(blind, gates):
        lang = b["id"][:2]
        assert a["id"] == b["id"]
        assert a["prompt"].startswith(p.GUIDE[lang])
        assert a["prompt"].split("Question: ")[1] == b["prompt"].split("Question: ")[1]
        assert p.t.study.qwen.pilot.TASK[lang] in b["prompt"]
    with pytest.raises(ValueError):
        p.inputs(lines[:-1], True)


def test_disagreement_missing_class_and_invalid():
    first = dict.fromkeys(r.IDS, True)
    second = {**first, "fr01": False, "fr02": None}
    ref = r.consensus(first, second)
    assert r.score(ref, first, "fr") == [6, 6, 6, 0, 0, 6, "—"]
    assert r.score({**first, "en01": False}, {**first, "en01": None}, "en") == [8, 7, 7, 1, 0, 7, 50]
    assert p.decode('{"category":"unknown"}', True) == "unknown"
    assert p.decode('{"category":"free text"}', True) is None
    assert p.decode('{"identifiable":1}', False) is None


def test_anonymous_replay(capsys):
    data = json.loads(p.ARCHIVE.read_text())
    for run in data.values():
        for row in run["rows"].values():
            assert set(row) == {"answer", "seconds", "input_tokens", "output_tokens"}
    r.report(data)
    assert capsys.readouterr().out == (p.ROOT / "PUBLIC_RESULTS.md").read_text()
    votes = dict.fromkeys(r.IDS, False)
    r.report(data, {"first": votes, "second": votes})
    assert "| human |" in capsys.readouterr().out
    data["Qwen"]["rows"].pop("fr01")
    with pytest.raises(ValueError, match="IDs"):
        r.validate(data)


def test_audit_vote_and_replay(capsys):
    from evals import public_audit as audit
    assert audit.vote('{"grounded":true,"category":"duration"}') is True
    assert audit.vote('{"grounded":false,"category":"interval"}') is False
    assert audit.vote('{"grounded":true,"category":"unknown"}') is False
    assert audit.vote('{"grounded":1,"category":"duration"}') is None
    data = json.loads(audit.ARCHIVE.read_text())
    audit.report(data, json.loads(p.ARCHIVE.read_text()))
    assert capsys.readouterr().out == (p.ROOT / "PUBLIC_AUDIT.md").read_text()


def test_blind_sheet(tmp_path):
    sheet = tmp_path / "blind.tsv"
    sheet.write_text("id\tquestion\tvote\n" + "".join(f"{k}\texample\t?\n" for k in reversed(r.IDS)))
    assert r.blind_votes(sheet) == dict.fromkeys(r.IDS)
