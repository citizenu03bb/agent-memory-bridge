"""Model-free checks for intervention isolation and paired scoring."""
from collections import Counter
import json

import pytest

from evals import glossary as g
from evals import glossary_report as report


def test_only_glossary_changes():
    jobs = {j["id"]: j for j in g.jobs()}
    prior = {j["id"]: j for j in g.t.jobs()}
    assert len(jobs) == len(g.jobs()) == len({j["prompt"] for j in jobs.values()}) == 120
    assert len({c["question"] for c in g.cases()}) == 96
    for c in g.cases():
        key = c["id"]
        if c["group"] == "original":
            assert key + "-base" not in jobs
            control = prior[key]
        else:
            control = jobs[key + "-base"]
        treatment = jobs[key + "-gloss"]
        lang = c["lang"]
        assert control["contract"] == treatment["contract"] == lang + "-question"
        assert control["prompt"].endswith("Question: " + c["question"])
        assert treatment["prompt"] == control["prompt"].replace(
            "Question: ", g.GLOSSARY[lang] + "Question: ")
        for label in g.t.TEMPLATES:
            assert g.t.p.labels(lang)[label] + " =" in g.GLOSSARY[lang]


def test_transfer_balance_and_scoring():
    for lang in ("fr", "en"):
        counts = Counter(c["prop"] for c in g.cases() if c["lang"] == lang and c["group"] != "original")
        assert counts == {**dict.fromkeys(g.t.TEMPLATES, 2), "unknown": 4}
        case = dict(lang=lang, prop="unknown", unit="s")
        raw = json.dumps(dict(requested_property=g.t.p.labels(lang)["unknown"], requested_unit="s"))
        assert g.baseline.score(case, {"response": raw})["exact"]
        assert not g.baseline.score(case, {"response": "{}"})["exact"]
    yes, no = dict(exact=True), dict(exact=False)
    assert report.changes([(no, yes), (yes, no), (yes, yes), (no, yes)]) == [2, 3, 2, 1]


def test_replay_glossary(capsys):
    data = json.loads(report.ARCHIVE.read_text())
    assert len(report.evaluate(data)) == 96
    report.report(data)
    assert capsys.readouterr().out == (g.t.p.ROOT / "GLOSSARY_RESULTS.md").read_text()
    data["rows"].pop()
    with pytest.raises(ValueError, match="Missing"):
        report.evaluate(data)
    data["settings"]["temporal"] = "stale"
    with pytest.raises(ValueError, match="inputs"):
        report.evaluate(data)
