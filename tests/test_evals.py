"""E0/E1 guardrails. No inference and no access to the private benchmark."""
import json
import os

import pytest

from evals.check import inspect
from evals.report import read_run, score
from evals.retrieve import retrieve
from evals.run import requests
from evals.scenarios import cases


def test_splits_and_no_answer_key_in_job_metadata():
    pilot, dev, reserved = ({c["id"] for c in cases(split)} for split in ("pilot", "dev", "holdout"))
    assert len(pilot) == 12 and len(dev) == 48 and len(reserved) == 12
    assert pilot < dev and dev.isdisjoint(reserved)
    jobs = list(requests())
    assert len(jobs) == 48 and len({(j["case"], j["arm"]) for j in jobs}) == 48
    assert all(not {"gold", "required", "fact"}.intersection(j) for j in jobs)


def test_cli_isolation_and_source_choice(tmp_path, monkeypatch):
    (tmp_path / "notes").mkdir()
    (tmp_path / "notes/leak.md").write_text("gateway private marker")
    monkeypatch.setenv("AMB_NEUTRAL_DIR", str(tmp_path))
    case = next(cases("pilot"))
    a, b, c, d = (retrieve(case, arm) for arm in "ABCD")
    assert all("private marker" not in p for p in (a, b, c, d))
    assert os.environ["AMB_NEUTRAL_DIR"] == str(tmp_path)
    assert "superseded" not in a and "superseded" in b
    assert c == d and "neutral:s2" in c
    case.update(required=["neutral:fake"], gold="fake")
    assert retrieve(case, "A") == a and retrieve(case, "B") == b


def test_silent_omission_and_unresolved_advice_diagnostics():
    dev = {c["family"]: c for c in cases("dev")}
    empty = json.dumps(dict(entries=[], missing_pins=[]))
    assert "silent_pin" in inspect(dev["pin"], "D", empty)[1]
    risky = json.dumps(dict(entries=[dict(id="neutral:s1", status="active", excerpt="use x")], missing_pins=[]))
    assert "unresolved" in inspect(dev["branch"], "C", risky)[1]
    assert not inspect(dev["overflow"], "D", retrieve(dev["overflow"], "D"))[1]


def test_strict_answer_and_source_metrics(tmp_path):
    case = next(c for c in cases("pilot") if c["family"] == "conflict")
    assert not score(case, "unknown")["correct"]
    assert not score(case, '{"answer":"unknown","sources":["neutral:s1"]}')["both"]
    assert score(case, json.dumps(dict(answer="unknown", sources=case["required"])))["both"]
    path = tmp_path / "partial"
    path.write_text("")
    with pytest.raises(ValueError, match="Incomplete"):
        read_run(path)


def test_archived_pilot_consistent():
    from pathlib import Path
    from evals.run import MODELS, signature
    path = Path(__file__).resolve().parents[1] / "evals/pilot-20261217.jsonl"
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    assert len(rows) == len({(r["model"], r["case"], r["arm"]) for r in rows}) == 96
    for model in MODELS:
        part = [r for r in rows if r["model"] == model]
        jobs = [{k: r[k] for k in ("case", "arm", "track", "hit", "prompt", "payload_bytes")} for r in part]
        assert len(jobs) == 48
        assert {r["fingerprint"] for r in part} == {signature(jobs, part[0]["settings"])}
