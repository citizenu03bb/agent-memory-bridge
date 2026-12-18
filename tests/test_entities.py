"""Offline checks for bilingual entity extraction."""
import json

import pytest

from evals import entities as pilot
from evals import entities_report as report
from evals import preindex_report as previous


def test_paired_prompts_and_gold():
    jobs = {j["id"]: j for j in pilot.jobs()}
    assert len(jobs) == len(pilot.jobs()) == 72
    prior = {(c["topic"], c["lang"], c["side"]): c for c in pilot.m.cases()}
    for c in pilot.cases():
        lang = c["lang"]
        key = c["topic"] + "-" + lang + "-"
        assert jobs[key+"question"]["prompt"].endswith(c["question"])
        assert c["main"] in c["question"]
        doc = key + c["mode"] + "-" + c["side"] + "-"
        base, copy = (jobs[doc+arm]["prompt"] for arm in ("base", "copy"))
        assert copy.replace(pilot.RULE[lang], "") == base and copy != base
        assert base.endswith(c["passage"]) and c["question"] not in base
        assert (pilot.REFERENCE[lang] in base) == (c["mode"] == "reference")
        original = prior[c["topic"], lang, c["side"]]
        names = {"Atlas": c["main"], "Boreal": c["distractor"]}
        expected = {(names[name], *fields) for name, *fields in previous.gold(original)}
        assert set(map(previous.fact_key, report.targets(c))) == expected


def test_reference_needs_antecedent_and_valid_negative():
    cases = [c for c in pilot.cases() if c["topic"] == "02" and c["lang"] == "en" and c["mode"] == "reference"]
    key = "02-en-reference-"
    calls = {"02-en-question": dict(entity="Lomir", requested_property="width", requested_unit="px")}
    for c in cases:
        calls[key+c["side"]+"-copy"] = dict(facts=list(report.targets(c)))
    rows = {k: dict(response=json.dumps(v), input_tokens=1, output_tokens=1, seconds=0.1, stop="stop")
            for k, v in calls.items()}
    stats, entities, pairs = report.measure(cases, rows, "copy")
    assert len(pairs) == 1 and len(entities) == stats["exact"] == 4
    negative = rows[key+"negative-copy"]
    negative["response"] = "invalid"
    assert not report.measure(cases, rows, "copy")[2]
    negative["response"] = json.dumps(calls[key+"negative-copy"])
    positive = calls[key+"positive-copy"]
    positive["facts"][1]["quote"] = "It is 720 px wide."
    rows[key+"positive-copy"]["response"] = json.dumps(positive)
    stats, entities, pairs = report.measure(cases, rows, "copy")
    assert not pairs and len(entities) == 4 and stats["exact"] == 3 and not stats["hits"]


def test_archive_replay(capsys):
    data = json.loads(pilot.ARCHIVE.read_text())
    report.report(data)
    assert capsys.readouterr().out == (pilot.m.p.ROOT / "ENTITIES_RESULTS.md").read_text()
    data["rows"].append(data["rows"][0])
    with pytest.raises(ValueError, match="duplicate"):
        report.validated(data)
    data["jobs"][0]["prompt"] += "!"
    with pytest.raises(ValueError, match="prompt"):
        report.validated(data)
