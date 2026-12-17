"""Offline regression checks for the opened fourth variants."""
import json

import pytest

from evals import holdout as final
from evals.scenarios import cases


def test_reserved_partition():
    dev = {case["id"] for case in cases("dev")}
    reserved = list(cases("holdout"))
    assert len(dev) == 48 and len(reserved) == 12
    assert {case["family"] for case in reserved} == {case["family"] for case in cases("pilot")}
    assert not dev.intersection(case["id"] for case in reserved)


def test_reserved_archive(capsys):
    data = json.loads(final.ARCHIVE.read_text())
    assert len(data["checks"]) == 48 and len(data["bis"]["rows"]) == 288
    final.report(data)
    assert capsys.readouterr().out == (final.bis.ROOT / "HOLDOUT_RESULTS.md").read_text()
    with pytest.raises(ValueError, match="design"):
        final.bis_report.paired(data["bis"])
    data["bis"]["rows"].pop()
    with pytest.raises(ValueError, match="missing"):
        final.bis_report.paired(data["bis"], "holdout")
