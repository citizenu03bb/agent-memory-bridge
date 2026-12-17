"""Model-free isolation, lifecycle and quality regression checks."""
import json
from threading import Event

import pytest

from evals import multifact as multi
from evals import preindex_report as report
from evals.preindex import Index, Passage, Version, compatible, facts
from evals.retrieve import retrieve
from evals.scenarios import cases


@pytest.fixture
def index(tmp_path):
    db = Index(tmp_path / "cache.sqlite")
    try:
        yield db
    finally:
        db.close()


V = {"en": Version("model", "prompt", "schema")}
P = Passage("Atlas runs for 12 min.", "en")
F = dict(observed_property="duration", observed_unit="min", quote=P.text, entity="Atlas", value="12")
Q = dict(requested_property="duration", requested_unit="s", entity="Atlas")


def test_multi_grounding():
    assert facts(P, json.dumps({"facts": [F, F]}), True) == [dict(F, context=P.text)]
    for change in (dict(quote="Atlas runs for 13 min."), dict(value="2"), dict(entity="Boreal"),
                   dict(entity="At"), dict(observed_unit="s")):
        assert not facts(P, json.dumps({"facts": [{**F, **change}]}), True)
    assert compatible(P, Q, F)
    assert not compatible(P, dict(Q, entity="Boreal"), F)
    assert not compatible(P, dict(Q, requested_property="interval"), F)


def test_failed_build_budget_and_visibility(index):
    visible = {"b": P, "a": P}
    ranked = ["hidden", "a", "b"]
    calls = []

    def fail(_):
        raise RuntimeError("offline")

    def fallback(p):
        calls.append(p)
        return [F]

    assert index.refresh(visible, V, fallback).result() == 2
    calls.clear()
    changed = {"en": Version("other", "prompt", "schema")}
    with pytest.raises(RuntimeError):
        index.refresh(visible, changed, fail).result()
    assert index.annotate(visible, changed, ranked) == {"a": None, "b": None}
    assert index.annotate(visible, changed, ranked, lambda: Q, fallback, 0) == {"a": None, "b": None}
    result = index.annotate(visible, changed, ranked, lambda: Q, fallback, 1)
    assert list(result) == ["a", "b"] and result == {"a": [F], "b": None}
    assert calls == [P]
    assert index.refresh(visible, changed, fallback).result() == 2
    assert index.lookup({"a": P}, changed, ranked) == {"a": [F]}
    assert index.annotate(visible, changed, ranked, lambda: fail(None)) == {"a": None, "b": None}


def test_bridge_during_blocked_worker(index):
    case = next(cases("pilot"))
    baseline = [retrieve(case, arm) for arm in "ABCD"]
    started, release = Event(), Event()

    def stall(_):
        started.set()
        if not release.wait(10):
            raise TimeoutError
        return [F]

    pending = index.refresh({"a": P}, V, stall)
    try:
        assert started.wait(5)
        assert [retrieve(case, arm) for arm in "ABCD"] == baseline
        assert index.annotate({"a": P}, V, ["a"]) == {"a": None}
        assert not pending.done()
    finally:
        release.set()
    assert pending.result() == 1


def test_question_and_passage_are_separate():
    jobs = {j["id"]: j for j in multi.jobs()}
    assert len(jobs) == 24
    for c in multi.cases():
        key = c["topic"] + "-" + c["lang"] + "-"
        doc = jobs[key + c["side"] + "-passage"]["prompt"]
        question = jobs[key + "shared-question"]["prompt"]
        assert c["question"] not in doc and c["passage"] not in question
        assert doc.endswith(c["passage"]) and question.endswith(c["question"])
        assert len(report.gold(c)) == 2


def test_archive_replay(capsys):
    data = json.loads(multi.ARCHIVE.read_text())
    report.report(data)
    assert capsys.readouterr().out == (multi.p.ROOT / "PREINDEX_RESULTS.md").read_text()
    data["rows"].pop()
    with pytest.raises(ValueError, match="Missing"):
        report.validated(data)
