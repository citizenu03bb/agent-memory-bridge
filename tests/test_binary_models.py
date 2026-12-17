"""Offline checks for a gate-only model swap."""
import json

import pytest

from evals import binary_models as pilot
from evals import binary_models_report as report


def test_model_swap(monkeypatch, tmp_path):
    previous = json.loads(pilot.qwen.ARCHIVE.read_text())
    cfg = pilot.config(previous, pilot.DIGEST)
    for k in ("options", "ollama", "schemas"):
        assert cfg[k] == previous["settings"][k]
    with pytest.raises(ValueError, match="digest"):
        pilot.config(previous, "0" * 64)
    job = previous["jobs"][0]
    requests = []

    def fake_local(path, data):
        assert path == "generate"
        requests.append(data)
        return dict(response='{"identifiable":true}', prompt_eval_count=100, eval_count=8)

    monkeypatch.setattr(pilot.p, "local", fake_local)
    for i, settings in enumerate((previous["settings"], cfg)):
        path = tmp_path / str(i)
        pilot.p.run_jobs(path, [job], settings)
        pilot.p.run_jobs(path, [job], settings)
    base, gemma = requests
    assert base["model"] == previous["settings"]["model"]
    assert gemma == {**base, "model": pilot.MODEL, "think": False}


def test_paired_wins_include_invalid():
    correct = dict(specific=False, decision=False)
    wrong = dict(specific=False, decision=True)
    invalid = dict(specific=False, decision=None)
    pairs = [(correct, wrong), (correct, invalid), (wrong, correct), (wrong, invalid)]
    assert report.wins(pairs) == [0, 2, 1, 1]


def test_model_replay(capsys):
    data = json.loads(report.ARCHIVE.read_text())
    pairs = report.evaluate(data)
    assert len(pairs) == 112
    for a, b in pairs:
        assert a["id"] == b["gate"]["id"]
        assert a["rule"] == b["rule"] and a["gloss"] == b["gloss"]
    report.report(data)
    assert capsys.readouterr().out == (pilot.p.ROOT / "BINARY_MODELS_RESULTS.md").read_text()
    data["rows"].pop()
    with pytest.raises(ValueError, match="Missing"):
        report.evaluate(data)
    data["jobs"][0]["prompt"] += "!"
    with pytest.raises(ValueError, match="inputs"):
        report.evaluate(data)
