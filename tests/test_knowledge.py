import json
import re

import pytest

from kafemanteia import ROOT, load_config
from kafemanteia.knowledge import KnowledgeBase


@pytest.fixture(scope="module")
def kb():
    return KnowledgeBase()


def test_at_least_100_sourced_symbols(kb):
    assert sum(s.status == "sourced" for s in kb.symbols.values()) >= 100


def test_vision_vocabulary_carries_no_meanings(kb):
    vocabulary = kb.vision_vocabulary()
    assert {key for entry in vocabulary for key in entry} == {"id", "name", "looks_like", "easily_confused_with", "seen_as"}
    assert not any(entry.pop("seen_as") for entry in vocabulary) or kb.learned  # the owner's words, may be Greek
    text = json.dumps(vocabulary, ensure_ascii=False)
    for symbol in kb.symbols.values():
        for meaning in symbol.meanings:
            assert meaning.text_el not in text
    assert not re.search(r"positive|negative|luck|fortune|omen|danger|success|[α-ω]", text, re.I)


def test_forbidden_topics_are_flagged(kb):
    topics = r"θάνατ|αρρώστ|υγεία|υγείας|ατυχήμ|ατύχημ|εγκυμοσ|μωρό|γέννησ|γονιμ|απόγον|μήνυσ|μηνύσ|διαζύγ|τυχερά|πίστωσ|στεγαστ"
    for where in [*kb.symbols.values()]:
        for meaning in where.meanings:
            if re.search(topics, meaning.text_el, re.I):
                assert meaning.restricted, f"{where.id}: {meaning.text_el}"


def test_copies_share_a_lineage(kb):
    for source in kb.sources.values():
        if source.copy_of:
            assert source.lineage == kb.sources[source.copy_of].lineage


def test_default_convention_is_sourced_and_usable(kb):
    convention = kb.conventions[load_config()["strategy"]["zone_convention"]]
    assert convention.usable
    lineages = {kb.sources[r.source].lineage for r in convention.rules["rim"]}
    assert len(lineages) >= 2


def test_path_and_bird_stay_unsupported(kb):
    assert kb.symbols["path"].status == "unverified"
    assert not any(set(c.symbols) == {"path", "bird"} for c in kb.combinations)


def test_config_zones_match_the_data(kb):
    assert set(load_config()["weights"]["zone"]) == set(kb.zones)


def test_loader_rejects_bad_data(tmp_path):
    for name in ("sources", "symbols", "combinations", "zones"):
        (tmp_path / f"{name}.json").write_text((ROOT / "data" / f"{name}.json").read_text(encoding="utf-8"))
    symbols = json.loads((tmp_path / "symbols.json").read_text())
    symbols[0]["meanings"][0]["source"] = "invented"
    (tmp_path / "symbols.json").write_text(json.dumps(symbols))
    with pytest.raises(ValueError, match="invented"):
        KnowledgeBase(tmp_path)
