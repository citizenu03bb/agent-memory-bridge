"""Model-free checks on the bilingual verifier and frozen paired design."""
import json

import pytest

from evals import properties as pilot
from evals import properties_report as report


def extraction(item):
    labels = pilot.labels(item["lang"])
    fields = {k: labels[item[k]] if k.endswith("property") else item[k] for k in pilot.KEYS}
    return dict(**fields, quote=item["span"])


def test_matched_bilingual_design_and_oracle():
    items = list(pilot.cases())
    assert len(items) == 48
    assert len({j["id"] for j in pilot.jobs()}) == 96
    assert len({j["prompt"] for j in pilot.jobs()}) == 96
    for a, b in zip(items[::2], items[1::2]):
        assert a["question"] == b["question"] and a["passage"] != b["passage"]
        assert a["side"] == "positive" and b["side"] == "negative"
        for c in (a, b):
            assert c["span"] in c["passage"]
            r = report.verify(c["lang"], c["passage"], "structured", json.dumps(extraction(c)))
            assert r["valid"] and r["copied"] and r["accepted"] == (c is a)
            assert r["prop"] == (c is a or c["kind"] == "unit")
            assert r["unit"] == (c is a or c["kind"] == "property")
    for lang in ("fr", "en"):
        for kind in ("property", "unit", "both"):
            assert sum(c["kind"] == kind and c["lang"] == lang for c in items) == 8


@pytest.mark.parametrize("text,unit,match", [
    ("12 MB", "MB", True), ("12 MB/s", "MB", False), ("12 MB", "MB/s", False),
    ("12 Mb", "MB", False), ("1,5 kW", "W", False), ("1,5 kW", "kW", True),
    ("43 °C", "°C", True), ("35 %", "%", True), ("only h", "h", False),
    ("122 min", "m", False), ("35 h", "unknown", False),
])
def test_unit_symbol_match(text, unit, match):
    assert report.value_unit(text, unit) == match


def test_reject_unknown_fabrication_and_missing_units():
    item = next(pilot.cases())
    gold = extraction(item)
    for updates in (dict(quote="999 min"), dict(quote="17"),
                    dict(requested_property="unknown", observed_property="unknown"),
                    dict(requested_unit="unknown", observed_unit="unknown"),
                    dict(requested_unit="none", observed_unit="none"),
                    dict(observed_unit="s", requested_unit="s")):
        result = report.verify("en", item["passage"], "structured", json.dumps({**gold, **updates}))
        assert result["valid"] and not result["accepted"]
    assert not report.verify("en", item["passage"], "structured", "null")["valid"]
    assert not report.verify("fr", item["passage"], "base", '{"answerable":1,"quote":"17"}')["valid"]


def test_incomplete_pairs_and_duplicate_calls_are_rejected():
    schemas = {lang + "-" + arm: pilot.schema(lang, arm)
               for lang in ("en", "fr") for arm in ("base", "structured")}
    cfg = dict(data=pilot.e2c.sha(pilot.DATA), schemas=schemas)
    jobs = pilot.jobs()
    row = dict(id=jobs[0]["id"], response="{}")
    archive = dict(jobs=jobs, settings=cfg, fingerprint=pilot.signature(jobs, cfg), rows=[row])
    with pytest.raises(ValueError, match="missing"):
        report.evaluate(archive)
    archive["rows"].append(row)
    with pytest.raises(ValueError, match="Duplicate"):
        report.evaluate(archive)


def test_replay_committed_report(capsys):
    data = json.loads(report.ARCHIVE.read_text())
    rows = report.evaluate(data)
    assert len(rows) == 96
    report.report(data, rows)
    assert capsys.readouterr().out == (pilot.ROOT / "PROPERTIES_RESULTS.md").read_text()
