"""Public R5 workflow replay and offline report checks."""
import json

import pytest

from evals import r5


def test_frozen_report(capsys):
    data = json.loads(r5.ARCHIVE.read_text())
    r5.validate(data, True)
    r5.report(data)
    assert capsys.readouterr().out == (r5.e4.ROOT / "R5_RESULTS.md").read_text()
    data["suites"]["E4bis"]["Pending"][0]["first"] -= 1
    with pytest.raises(ValueError, match="warning|Pending"):
        r5.validate(data, True)


def test_public_workflows():
    archive = json.loads(r5.ARCHIVE.read_text())
    data = r5.collect()
    r5.validate(data, False)
    for suite, arms in data["suites"].items():
        for arm, (counts, _) in arms.items():
            frozen = archive["suites"][suite][arm][0]
            assert {k: v for k, v in counts.items() if not k.endswith("_bytes")} == {
                k: v for k, v in frozen.items() if not k.endswith("_bytes")}
