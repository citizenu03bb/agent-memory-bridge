"""French ranking, threshold selection and loopback isolation. No model needed."""
import json
import pytest

from agent_memory_bridge.graph.core import _tokens
from agent_memory_bridge.brief import brief
from agent_memory_bridge.config import get_neutral_notes_dir
from evals import e2c2


@pytest.mark.parametrize("word,plain", [
    ("Télécommande", "telecommande"), ("DÉPÔT", "depot"), ("e\u0301checs", "echecs"),
    ("œuvre", "oeuvre"), ("coeur", "coeur"), ("TV", "tv"), ("IA", "ia"),
    ("synchronisation", "synchronisation"), ("hôtel", "hotel"), ("Noël", "noel"),
])
def test_whole_words(word, plain):
    assert _tokens(word) == _tokens(plain) == [plain]


def test_french_boundaries_and_code():
    assert _tokens("L’arrêt d’un téléviseur et la TV") == ["arret", "televiseur", "tv"]
    assert _tokens("le de un ou à du `téléphone` [[déjà-vu]]") == []
    assert _tokens("sans son") == ["sans", "son"]


def test_brief_accented_and_short_queries():
    notes = get_neutral_notes_dir()
    (notes / "fiche.md").write_text("---\nscope: project:demo\n---\nTélécommande TV du salon")
    for query in ("telecommande", "TV"):
        assert "neutral:fiche" in brief("demo", query)
    assert "neutral:fiche" not in brief("demo", "commande")


def test_topic_split_and_threshold_selection():
    cal, val = map(e2c2.queries, ("cal", "val"))
    assert not {q[0] for q in cal if q[0]} & {q[0] for q in val if q[0]}
    for split in (cal, val):
        assert len(split) == 36 and sum(q[0] is None for q in split) == 24
        assert len({q[3] for q in split}) == 36
    scores = [{q[0]: 0.6} if q[0] else {"d": 0.4} for q in cal]
    scores[1]["d"] = 0.9
    cutoff, curve = e2c2.calibrate(cal, scores)
    assert cutoff == 0.41 and len(curve) == 61
    assert e2c2.calibrate(cal, [{"x": 1}] * 36)[0] is None


def test_local_history_only_returns_aggregates(monkeypatch, tmp_path):
    notes = get_neutral_notes_dir()
    (notes / "sensitive.md").write_text("---\nscope: project:demo\n---\nPrivate example")
    (notes / "other.md").write_text("---\nscope: project:other\n---\nExclude this")
    manifest = tmp_path / "manifest"
    manifest.write_text("demo|private query|sensitive\n")

    def encoder(text):
        assert "Exclude this" not in text
        return [[1.0]]

    monkeypatch.setattr(e2c2, "encode", encoder)
    result = e2c2.private(manifest, 0.5)
    assert result["scores"]["selected"]["top3"] == 1
    assert "private" not in json.dumps(result).lower() and "sensitive" not in json.dumps(result)
    assert len(list(e2c2.windows("a" * 1200))) == 1
    assert list(e2c2.windows("a" * 1201))[-1] == "a" * 161


def test_offline_calibration_archive():
    from evals.e2c2_report import validate
    data = json.loads((e2c2.ROOT / "e2c2.json").read_text())
    validate(data)
    assert set(data["history"]) == {"notes", "queries", "scores", "diagnostic"}
    data["threshold"] = 0.01
    with pytest.raises(ValueError, match="Calibration mismatch"):
        validate(data)
