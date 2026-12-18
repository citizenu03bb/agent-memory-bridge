"""Public offline checks for the E4 ter factorial replay."""
import json

import pytest

from evals import e4ter as pilot
from evals import e4ter_report as report


def test_temporal_order_and_ties():
    controls = {(case, lang): h for case, lang, _, h in pilot.controls()}
    assert len(controls) == 22
    for lang in ("fr", "en"):
        for case, expected in (("tie", "dispute"), ("late-import", "reverse"), ("same-day", "forward")):
            h = controls[case, lang]
            assert report.decision(pilot.detect(h, "base")[0]) == "dispute"
            assert report.decision(pilot.detect(h, "T")[0]) == expected


def test_protection_and_updates():
    for case, _, gold, h in pilot.controls():
        arm = "L" if case in ("obligation", "partial", "task", "requirement-change") else "S"
        if case in ("same-day", "late-import"):
            continue
        assert report.decision(pilot.detect(h, arm)[0]) == gold


def test_anonymous_features_and_prefix_invariance():
    for h in json.loads(pilot.ARCHIVE.read_text()):
        assert set(h) == {"minute", "day", "pairs"}
        for j, row in enumerate(h["pairs"]):
            assert len(row) == j
            for f in row:
                assert set(f) == {"life", "overlap", "guard", "change"}
                assert f["life"] in {"advance", "protect", "neutral"}
            for arm in pilot.ARMS:
                prefix = {k: v[:j+1] for k, v in h.items()}
                assert pilot.detect(prefix, arm) == pilot.detect(h, arm)[:j]


def test_frozen_baseline_and_report(capsys):
    features = json.loads(pilot.ARCHIVE.read_text())
    rows = report.reference()
    s = report.real(features, rows, "base")
    assert (s["new"], s["prompted"], s["typed"], s["compatible_flags"]) == (6, 5, 0, 4)
    rows[0]["events"][0]["pending"] = []
    with pytest.raises(ValueError, match="baseline"):
        report.real(features, rows, "TLS")
    report.report()
    assert capsys.readouterr().out == (pilot.e4.ROOT / "E4TER_RESULTS.md").read_text()
