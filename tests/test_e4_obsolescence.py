"""Offline checks for E4, including every CLI observation."""
import json

from evals import e4, e4_report


def test_prefix_isolation_and_metadata():
    seen = {}
    for s in e4.histories():
        key = s["history"], s["lang"]
        previous = seen.get(key, {})
        assert len(s["notes"]) == s["step"] == len(previous) + 1
        assert list(s["notes"].items())[:-1] == list(previous.items())
        assert all(a in s["notes"] and b in s["notes"] for a, b, _ in s["gold"])
        assert all(k is None or k in s["notes"] for _, k in s["queries"])
        assert all(e4.action(text) for text in s["notes"].values())
        seen[key] = s["notes"]
    assert len(seen) == 32


def test_effective_date_scope_and_conflict():
    notes = {"x": "2026-02-01 Production proxy port now uses `8080`.",
             "y": "2026-01-01 Production proxy port uses `80`."}
    assert e4.propose(notes) == [("x", "y", "supersedes")]
    notes["y"] = notes["y"].replace("Production", "Staging")
    assert not e4.propose(notes)
    notes["y"] = "2026-02-01 Production proxy port uses `80`."
    assert e4.propose(notes) == [("y", "x", "contradicts")]


def test_repeated_value_needs_current_source_and_conflict_needs_evidence():
    notes = dict(a="`A`", b="`B`", c="`A`")
    gold = [("b", "a", "supersedes"), ("c", "b", "supersedes")]
    entry = dict(id="neutral:a", excerpt=notes["a"])
    assert not e4.score([entry], notes, gold, "c")["correct"]
    assert e4.score([dict(entry, current="neutral:c")], notes, gold, "c")["correct"]
    assert not e4.score([], notes, [("b", "a", "contradicts")], None)["correct"]


def test_full_replay_and_report(capsys):
    rows = [json.loads(line) for line in e4.ARCHIVE.read_text().splitlines()]
    assert len(rows) == 152
    actual = [r for reverse in (False, True) for r in e4.replay(reverse)]
    assert json.loads(json.dumps(actual)) == rows
    assert all(r["arms"]["oracle"]["correct"] for r in rows)
    e4_report.report(rows)
    assert capsys.readouterr().out == (e4.ROOT / "E4_RESULTS.md").read_text()
