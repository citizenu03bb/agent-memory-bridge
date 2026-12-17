"""Verify the frozen pilot contract and strict scoring without Ollama."""
import json
from itertools import product

import pytest

from evals.bis import MODELS, PARTS, tasks
from evals.bis_report import decode, paired
from evals.run import signature
from evals.scenarios import cases


def test_independent_requests_same_evidence():
    jobs = list(tasks())
    assert len(jobs) == 96
    for decision, citation in zip(jobs[::2], jobs[1::2]):
        assert set(decision["schema"]["properties"]) == {"answer"}
        assert set(citation["schema"]["properties"]) == {"sources"}
        assert decision["prompt"].rsplit("\n", 1)[0] == citation["prompt"].rsplit("\n", 1)[0]
        assert decode(decision, '{"answer":"unknown"}') == "unknown"
        assert decode(decision, '{"answer":"imaginary"}') is None
        assert decode(decision, '{"answer":"unknown","sources":[]}') is None
        assert decode(citation, '{"sources":[]}') == []
        assert decode(citation, '{"sources":["neutral:invented"]}') is None
        assert decode(citation, "incomplete") is None


def test_pairing_guards_and_abstention():
    jobs = list(tasks())
    archive = dict(jobs=jobs, settings={}, fingerprint=signature(jobs, {}), rows=[])
    for model, case, arm, part in product(MODELS, cases("pilot"), "ABCD", PARTS):
        archive["rows"].append(dict(model=model, case=case["id"], arm=arm, part=part,
                                    response=json.dumps({part: [] if part == "sources" else "unknown"}),
                                    seconds=1, input_tokens=2, output_tokens=3))
    pairs = paired(archive)
    assert len(pairs) == 144
    assert all(r["abstain"] and not r["both"] and r["input_tokens"] == 4 for r in pairs)
    archive["rows"].append(archive["rows"][-1])
    with pytest.raises(ValueError, match="duplicate"):
        paired(archive)
    archive["rows"] = archive["rows"][:-2]
    with pytest.raises(ValueError, match="missing"):
        paired(archive)
    archive["jobs"][0]["prompt"] += "changed"
    with pytest.raises(ValueError, match="mismatch"):
        paired(archive)


def test_frozen_bis_results():
    from evals.bis_report import ARCHIVE
    archive = json.loads(ARCHIVE.read_text())
    pairs = paired(archive)
    assert len(archive["rows"]) == 288 and len(pairs) == 144
    assert all(r["valid"] for r in pairs)
    for model, expected in zip(MODELS, [(5, 3), (10, 5), (10, 9)]):
        arm = [r for r in pairs if r["model"] == model and r["arm"] == "D"]
        assert (sum(r["correct"] for r in arm), sum(r["both"] for r in arm)) == expected
