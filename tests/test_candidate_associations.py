"""Offline checks for the candidate-selection evaluation."""
import json

import pytest

from evals import candidates as pilot
from evals import candidates_report as report


def test_candidate_coverage_and_no_question_hints():
    jobs = {j["contract"]: j for j in pilot.jobs()}
    assert len(jobs) == len(pilot.jobs()) == 40
    for c in pilot.links.cases():
        lines, lang = c["lines"], c["lang"]
        prompt, schema = pilot.build(lines, lang)
        assert prompt == jobs[pilot.links.key(c)]["prompt"]
        assert c["question"] not in prompt
        slots = pilot.candidates(lines)
        assert len(slots) == (1 if c["mode"] == "ambiguous" else 2)
        for key, (end, _, _, names) in slots.items():
            assert all(i < end for i in names.values())
            assert schema["properties"][key]["properties"]["subject"]["enum"] == sorted(names) + ["NONE"]
        answers = {}
        for link, fact in zip(c["links"], pilot.links.baseline.targets(c)):
            start, end = link
            assert slots[f"M{end}"][3][fact["entity"]] == start
            answers[f"M{end}"] = dict(subject=fact["entity"], property=fact["observed_property"])
        if answers:
            decoded = report.decode(lines, lang, json.dumps(answers))
            _, facts = pilot.previous.extract(c, json.dumps(decoded), "ids")
            assert {pilot.previous.endpoints(lines, f) for f in facts} == set(c["links"])


def test_none_invalid_and_competing_subject():
    c = next(c for c in pilot.links.cases() if c["mode"] == "ambiguous")
    lines = c["lines"]
    for name in ("NONE", c["main"], c["distractor"], "outside"):
        response = json.dumps({"M3": dict(subject=name, property="duration")})
        decoded = report.decode(lines, "en", response)
        if name == "NONE":
            assert decoded == {"facts": []}
        elif name == "outside":
            assert decoded is None
        else:
            assert decoded["facts"][0]["entity"] == name
    for raw in ("{}", "null", "invalid", '{"M3":{"subject":"NONE","property":"bad"}}'):
        assert report.decode(lines, "en", raw) is None


def test_archive_replay(capsys):
    data = json.loads(pilot.ARCHIVE.read_text())
    report.report(data)
    assert capsys.readouterr().out == (pilot.m.p.ROOT / "CANDIDATES_RESULTS.md").read_text()
    data["rows"].append(data["rows"][0])
    with pytest.raises(ValueError, match="duplicate"):
        report.validated(data)
    data["jobs"][0]["prompt"] += "!"
    with pytest.raises(ValueError, match="prompt"):
        report.validated(data)
