"""Read-only review candidates and frozen E4 regressions."""
import json
from types import SimpleNamespace

import pytest

from agent_memory_bridge.core import get_neutral_notes_dir, serialize_frontmatter
from agent_memory_bridge.graph.core import Graph, note_from
from agent_memory_bridge.graph.critical import CriticalIndex
from agent_memory_bridge.obsolescence import detect_obsolescence
from evals import r1


OLD = "North gateway port is 443."
NEW = "North gateway port now uses 8443."


def pair(old=OLD, new=NEW, before=None, after=None, link=None):
    nodes = {}
    for key, body, day, extra in (("neutral:a", old, "01", before), ("neutral:b", new, "02", after)):
        meta = {"date": "2026-01-" + day, "scope": "project:test", **(extra or {})}
        nodes[key] = note_from(key, serialize_frontmatter(meta, body))
    records = {("neutral:b", "neutral:a"): {"relation": link}} if link else {}
    graph = SimpleNamespace(nodes=nodes, critical=CriticalIndex(nodes, records))
    return detect_obsolescence(graph, "neutral:b")


def test_graph_multiple_predecessors_no_side_effects():
    folder = get_neutral_notes_dir()
    for i, body in enumerate((OLD, "North gateway port is 80.", NEW)):
        (folder / f"n{i}.md").write_text(serialize_frontmatter({"date": f"2026-01-0{i+1}"}, body))
    graph = Graph(source="all", strict=True)
    before = {p: p.read_bytes() for p in folder.iterdir()}
    result = detect_obsolescence(graph, "neutral:n2")
    assert result == detect_obsolescence(graph, "neutral:n2")
    assert [(p.src, p.dst, p.kind) for p in result] == [
        ("neutral:n2", "neutral:n0", r1.REPLACE), ("neutral:n2", "neutral:n1", r1.REPLACE)]
    assert all(graph.critical.resolve(k)["status"] == "active" for k in graph.nodes)
    assert before == {p: p.read_bytes() for p in folder.iterdir()}
    with pytest.raises(KeyError):
        detect_obsolescence(graph, "neutral:absent")


@pytest.mark.parametrize("link", ["supersedes", "contradicts"])
def test_explicit_decisions_win(link):
    assert not pair(link=link)
    assert pair(link="related")[0].kind == r1.REPLACE


@pytest.mark.parametrize("extra", [{"scope": "project:other"}, {"scope": "shared"},
                                    {"scope": "invalid"}, {"kind": "attempt"}])
def test_visibility_and_attempts(extra):
    assert not pair(after=extra)
    assert not pair(before=extra)


@pytest.mark.parametrize("date", ["bad", "2026-01-01", "2026-01-01T22:10:00"])
def test_missing_order(date):
    p, = pair(after={"date": date})
    assert p.kind == r1.CONFLICT and "ambiguous_time" in p.reasons


def test_minute_precision_and_effective_order():
    p, = pair(before={"date": "2026-01-02T00:01:59+01:00"},
              after={"date": "2026-01-01T23:01:01Z"})
    assert p.kind == r1.CONFLICT
    p, = pair(NEW, OLD, {"effective_at": "2026-03-04"}, {"effective_at": "2026-03-02"})
    assert p.src == "neutral:a" and p.kind == r1.REPLACE and "effective_order" in p.reasons
    p, = pair(after={"effective_at": "2026-03-04"})
    assert p.kind == "needs_context" and "mixed_date_basis" in p.reasons


def test_tags_corroborate_but_do_not_establish_a_match():
    a, b = "Quota `10`", "Quota `12`"
    assert not pair(a, b)
    meta = {"tags": ["limits"]}
    p, = pair(a, b, meta, meta)
    assert "shared_tags" in p.reasons
    assert not pair(a, "Delay `12`", meta, meta)


@pytest.mark.parametrize("text", [OLD, "North gateway port now uses 443.",
                                  "North gateway also adds port 80.", "  ", "[[gateway]]"])
def test_no_change(text):
    assert not pair(new=text)


@pytest.mark.parametrize("text", ["South gateway port now uses 80.",
                                  "North gateway port now uses 80?",
                                  "North gateway port might now use 80.",
                                  "North gateway port is not 80."])
def test_uncertain(text):
    p, = pair(new=text)
    assert p.kind == "needs_context"


def test_rename_requires_matching_subject():
    rename = "Le nom du projet Atlas est renommé en `Ciel`."
    assert not pair("Étendre le projet Atlas aux `contacts`.", rename)
    p, = pair("Le nom du projet Atlas est `Aube`.", rename)
    assert p.kind == r1.REPLACE and "migration" in p.reasons


def test_replay_public_controls():
    rows = list(r1.synthetic())
    assert len(rows) == 36 + 22
    assert rows == list(r1.synthetic(reverse=True))
    assert [(suite, case, lang) for suite, case, lang, got, gold in rows if got != gold] == [
        ("E4", case, lang) for case in ("trace", "sync") for lang in ("en", "fr")]


def test_frozen_real_decisions():
    assert r1.score(json.loads(r1.ARCHIVE.read_text())) == dict(
        pairs=24, obsolete=6, found=5, typed=4, alerts=6, compatible=0, wrong=0)


def test_literal_subject_is_not_a_setting():
    p, = pair("`atlas` gateway port is 443.", "`orion` gateway port now uses 8443.")
    assert p.kind == "needs_context" and "subject_mismatch" in p.reasons


def test_title_alone_cannot_connect_different_topics():
    meta = {"title": "Project infrastructure update"}
    assert not pair("Workers `2`", "Queues now `4`", meta, meta)


# Long multi-fact notes: whole-text cues must not decide; aligned statements do.
FILLER = ("Context: the operator reviewed the rollout notes with the team and recorded "
          "follow up items about monitoring dashboards, alert routing, retention windows, "
          "documentation owners and quarterly capacity planning for the platform.")
SERVER_OLD = ("Live `media-server.service` upgraded to build abc123, cache=1500 (~120 pp / 19.8 t/s).\n"
              "- Verified with a short prompt on the evening of the upgrade.\n" + FILLER)
SERVER_NEW = ("Final live `media-server.service` tuning: build abc123+prefetch, cache=1500, "
              "share=0.6 (140 pp / 21.9 t/s).\n- Prefetch flag also enabled in the unit.\n" + FILLER)


def long_pair(old, new, before=None, after=None):
    # Titles are plain summaries, like real ones, without inline code.
    return pair(old, new, {"title": old.split("\n")[0].replace("`", ""), **(before or {})},
                {"title": new.split("\n")[0].replace("`", ""), **(after or {})})


def test_unrelated_long_notes_stay_quiet():
    # Two shared words, differing literals and a requirement word anywhere used to flag.
    git = ("Projects for publication must use the no-reply identity `id@example` for Pat.\n" + FILLER)
    health = ("Pat tracks a 2018 to 2026 recovery pattern per weekly review notes.\n"
              "Publication of the diary is not planned.\n" + FILLER.replace("platform", "household"))
    assert not long_pair(git, health)


def test_long_notes_compare_their_summaries():
    p, = long_pair(SERVER_OLD, SERVER_NEW, {"tags": ["media"]}, {"tags": ["media"]})
    assert (p.src, p.dst, p.kind) == ("neutral:b", "neutral:a", r1.REPLACE)
    assert {"current_state", "statement_match"} <= set(p.reasons)


def test_long_notes_need_a_shared_subject():
    other = ("Nightly `backup-agent.service` retention: keep=30 days, compress=zstd.\n"
             "- Restore drill also scheduled for the platform.\n" + FILLER)
    assert not long_pair(SERVER_OLD, other, {"tags": ["media"]}, {"tags": ["backup"]})


def test_long_progress_reports_complete_each_other():
    b = "Checkpoint B: phases 1 and 2 finished, ready for phases 3 and 4.\n" + FILLER
    d = "Checkpoint D: phases 1 to 4 finished end to end.\n" + FILLER
    p, = long_pair(b, d, {"tags": ["checkpoint"]}, {"tags": ["checkpoint"]})
    assert (p.src, p.kind) == ("neutral:b", r1.REPLACE) and "completion" in p.reasons
