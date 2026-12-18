"""Model-free coverage for subject and measurement links."""
import json

import pytest

from evals import links as pilot
from evals import links_report as report


def linked(c):
    return [dict({k: v for k, v in fact.items() if k != "quote"}, subject_id=a, measurement_id=b)
            for (a, b), fact in zip(c["links"], pilot.baseline.targets(c))]


def test_fixtures_and_reconstruction():
    jobs = {j["id"]: j for j in pilot.jobs()}
    prior = {j["id"]: j for j in pilot.prior.jobs()}
    assert len(jobs) == len(pilot.jobs()) == 64 and not jobs.keys() & prior.keys()
    for c in pilot.cases():
        key = pilot.key(c)
        assert c["passage"] == " ".join(c["lines"])
        assert prior[c["topic"]+"-"+c["lang"]+"-question"]["prompt"].endswith(c["question"])
        assert (jobs | prior)[key+"-copy"]["prompt"].endswith(c["passage"])
        prompt = jobs[key+"-ids"]["prompt"]
        assert c["question"] not in prompt
        for i, line in enumerate(c["lines"], 1):
            assert f"[{i}] {line}" in prompt
        rows = linked(c)
        _, facts = report.extract(c, json.dumps(dict(facts=rows[::-1])), "ids")
        assert len(facts) == (0 if c["mode"] == "ambiguous" else 2)
        for f, (a, b) in zip(facts, reversed(c["links"])):
            assert f["quote"] == " ".join(c["lines"][a-1:b])
            assert report.endpoints(c["lines"], f) == (a, b)


def test_wrong_ids_do_not_borrow_evidence_from_intervening_sentences():
    c = next(c for c in pilot.cases() if c["mode"] == "ordinal")
    first, second = linked(c)

    def decode(row):
        return report.extract(c, json.dumps(dict(facts=[row])), "ids")

    for bad in (0, 5, "1", True):
        assert decode(dict(first, subject_id=bad)) is None
    assert decode(dict(first, measurement_id=4))[1] == []
    assert decode(dict(second, subject_id=1))[1] == []
    assert decode(dict(second, subject_id=4))[1] == []


def test_plausible_but_unsupported_assignment_is_counted():
    c = next(c for c in pilot.cases() if c["mode"] == "ambiguous")
    positive = next(c for c in pilot.cases() if c["mode"] == "ordinal")
    calls = pilot.baseline.validated(json.loads(pilot.prior.ARCHIVE.read_text()))
    entry = dict(input_tokens=1, output_tokens=1, stop="stop")
    calls[pilot.key(c)+"-ids"] = entry
    entry["response"] = json.dumps(dict(facts=linked(positive)[:1]))
    stats, _ = report.measure([c], calls, "ids")
    assert stats["wrong_link"] == stats["kept"] == 1 and stats["exact"] == 0
    entry["response"] = '{"facts":[]}'
    assert report.measure([c], calls, "ids")[0]["empty"] == 1
    entry["response"] = "{}"
    stats, _ = report.measure([c], calls, "ids")
    assert stats["invalid"] == 1 and stats["empty"] == 0


def test_replay(capsys):
    data = json.loads(pilot.ARCHIVE.read_text())
    report.report(data)
    assert capsys.readouterr().out == (pilot.m.p.ROOT / "LINKS_RESULTS.md").read_text()
    data["rows"].pop()
    with pytest.raises(ValueError, match="Missing"):
        report.validated(data)
    data["jobs"][0]["prompt"] += "!"
    with pytest.raises(ValueError, match="prompt"):
        report.validated(data)
