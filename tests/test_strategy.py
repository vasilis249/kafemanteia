import pytest
from shapes import EXAMPLE, cup, shape

from kafemanteia import cli
from kafemanteia.knowledge import KnowledgeBase
from kafemanteia.strategy import interpret

KB = KnowledgeBase()


def run(config, *shapes):
    return interpret(cup(*shapes), KB, config)


def test_score_is_confidence_times_size_times_zone(config):
    config["weights"]["zone"]["rim"] = 2.0
    s = run(config, shape("s1", "bird", 0.5, "rim", size="large"))
    assert s.table[0].score == pytest.approx(0.5 * 1.3 * 2.0)


def test_example_cup(config):
    s = interpret(EXAMPLE, KB, config)
    assert [r.shape_id for r in s.symbols] == ["s2", "s1", "s3", "s5", "s4"]
    outcomes = {r.shape_id: r.outcome for r in s.table}
    assert outcomes["s7"] == outcomes["s9"] == "no usable sourced meaning"  # unverified, restricted
    assert outcomes["s8"].startswith("unclear") and outcomes["s6"].startswith("weaker")
    assert {r.shape_id: r.timing for r in s.symbols} == {
        "s1": "near_future", "s2": "present", "s3": "past", "s4": "near_future", "s5": "present"}
    assert next(r for r in s.symbols if r.shape_id == "s2").emphasised  # dots at 8, mountain at 9
    assert not s.quiet_cup


def test_no_meaning_with_a_forbidden_topic_is_ever_chosen(config):
    from kafemanteia.knowledge import ATTRIBUTES
    banned = {m.text_el for s in KB.symbols.values() for m in s.meanings if m.restricted}
    allowed = {m.text_el for s in KB.symbols.values() for m in s.meanings if not m.restricted}
    for symbol in KB.symbols:
        for zone in KB.zones:
            for attribute in [None, *ATTRIBUTES]:
                s = run(config, shape("s1", symbol, zone=zone, attributes=[attribute] if attribute else []))
                texts = {m.text_el for r in s.symbols for m in r.meanings}
                assert not texts & (banned - allowed), symbol


def test_zone_meaning_comes_first_and_only_in_its_zone(config):
    hat = run(config, shape("s1", "hat", zone="bottom")).symbols[0].meanings
    assert "αντίζηλος" in hat[0].text_el and hat[0].zone_specific
    assert not any("αντίζηλος" in m.text_el for m in run(config, shape("s1", "hat", zone="rim")).symbols[0].meanings)


def test_visible_features_decide(config):
    assert run(config, shape("s1", "arrow")).symbols == []  # every sourced meaning depends on the direction
    up = run(config, shape("s1", "arrow", attributes=["points_up"])).symbols[0]
    assert up.meanings[0].tone == "positive" and len(up.meanings) == 1


def test_disagreement_inside_a_symbol_is_kept(config):
    owl = run(config, shape("s1", "owl")).symbols[0]
    assert owl.tension == "within_symbol" and {m.tone for m in owl.meanings} >= {"positive", "negative"}


def test_opposite_symbols_become_a_tension(config):
    s = run(config, shape("s1", "bird", 0.8), shape("s2", "cat", 0.7), shape("s3", "sun", 0.6))
    assert s.tensions == [("s1", "s2")] and s.mood == "bright"


def test_only_sourced_pairs_are_combined(config):
    near = run(config, shape("s1", "archery_bow", clock=9), shape("s2", "arrow", clock=10, attributes=["points_up"]))
    assert [c.shape_ids for c in near.combinations] == [["s1", "s2"]]
    assert run(config, shape("s1", "archery_bow", clock=9), shape("s2", "arrow", clock=3)).combinations == []
    assert run(config, shape("s1", "path"), shape("s2", "bird")).combinations == []
    assert run(config, shape("s1", "ring"), shape("s2", "cross")).combinations == []  # restricted: divorce


def test_angel_softens_the_mood(config):
    assert run(config, shape("s1", "cat"), shape("s2", "wolf")).mood == "cautious"
    s = run(config, shape("s1", "cat"), shape("s2", "wolf"), shape("s3", "angel", 0.3))
    assert s.mood == "bright" and "ακυρώνει" in s.combinations[0].text_el


def test_quiet_cup(config):
    s = run(config, shape("s1", "bird"), shape("s2", "unclear"), shape("s3", "path"))
    assert s.quiet_cup and len(s.symbols) == 1
    assert run(config).quiet_cup


def test_convention_can_be_switched_but_not_to_an_unusable_one(config):
    config["strategy"]["zone_convention"] = "rim_is_now"
    assert run(config, shape("s1", "bird", zone="rim")).symbols[0].timing == "present"
    config["strategy"]["zone_convention"] = "turkish_halves"
    with pytest.raises(ValueError, match="comparison only"):
        run(config, shape("s1", "bird"))


def test_explain_command(tmp_path, capsys):
    path = tmp_path / "shapes.json"
    path.write_text(EXAMPLE.model_dump_json())
    assert cli.main(["explain", str(path)]) == 0
    assert "tension: s1 against s3" in capsys.readouterr().out
    assert cli.main(["explain", str(tmp_path / "nothing.json")]) == 2
