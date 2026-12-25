"""Shapes here are typed in by hand to test the merging. They are not model output."""

import json

import pytest
from conftest import FakeClaude, text_of
from cup import drawn_cup

from kafemanteia import cli, detect
from kafemanteia.knowledge import KnowledgeBase
from kafemanteia.photos import Photo

SIZES = {"above": (1600, 1200), "left": (1600, 1200)}


def seen(symbols, box=(100, 100, 300, 300), **extra):
    fields = {"kind": "figure", "visible": "test shape", "zone": "walls", "clock": 9, "size": "medium",
              "made_of": "dark_grounds", "attributes": [], "photo": "left"} | extra
    return detect.SeenShape(
        candidates=[{"symbol": s, "confidence": c} for s, c in symbols.items()],
        box=dict(zip(("left", "top", "right", "bottom"), box)), **fields)


def merge(*runs, config):
    return detect.merge(list(runs), config["detection"], SIZES)


def test_shape_needs_two_runs(config):
    bird, fish = seen({"bird": 0.8}), seen({"fish": 0.9}, box=(900, 600, 1100, 800), clock=2)
    result = merge([bird], [bird, fish], [bird], config=config)
    assert [(s.symbol, s.runs_found) for s in result.shapes] == [("bird", 3)]
    assert result.single_run_shapes == 1 and result.agreement == 0.5


def test_a_missing_run_lowers_confidence(config):
    bird = seen({"bird": 0.9})
    assert merge([bird], [bird], [bird], config=config).shapes[0].confidence == pytest.approx(0.9)
    assert merge([bird], [], [bird], config=config).shapes[0].confidence == pytest.approx(0.6)


def test_same_place_different_names_is_one_unclear_shape(config):
    result = merge([seen({"bird": 0.7})], [seen({"fish": 0.7})], [seen({"tree": 0.7})], config=config)
    assert [(s.symbol, s.runs_found) for s in result.shapes] == [("unclear", 3)]


def test_no_candidates_stays_unclear(config):
    assert merge([seen({})], [seen({})], [], config=config).shapes[0].symbol == "unclear"


def test_clock_wraps_and_tolerates_one_hour(config):
    def at(clock):
        return seen({"bird": 0.8}, clock=clock)
    assert len(merge([at(12)], [at(1)], config=config).shapes) == 1
    assert len(merge([at(12)], [at(3)], config=config).shapes) == 0


def test_boxes_must_overlap_in_the_same_photo(config):
    far = seen({"bird": 0.8}, box=(1200, 900, 1400, 1100))
    assert merge([seen({"bird": 0.8})], [far], config=config).shapes == []


def test_same_shape_in_two_photos_matches_by_name_and_place(config):
    other = seen({"bird": 0.8}, photo="above", box=(10, 500, 60, 600))
    assert merge([seen({"bird": 0.8})], [other], config=config).shapes[0].symbol == "bird"


def test_two_neighbours_are_not_swallowed_by_one(config):
    a, b = seen({"bird": 0.8}, box=(100, 100, 300, 300)), seen({"bird": 0.8}, box=(180, 100, 380, 300))
    assert len(merge([a, b], [a, b], [a, b], config=config).shapes) == 2


def test_impossible_output_is_dropped():
    shapes = [seen({"unicorn": 0.9, "bird": 1.7}), seen({"bird": 0.5}, photo="saucer"),
              seen({"bird": 0.5}, box=(5000, 10, 6000, 20))]
    kept = detect.clean(shapes, {"bird"}, SIZES)
    assert [[(c.symbol, c.confidence) for c in s.candidates] for s in kept] == [[("bird", 1.0)]]


def test_the_vision_step_never_receives_or_returns_meanings():
    kb = KnowledgeBase()
    prompt = detect.build_prompt(kb.vision_vocabulary())
    for symbol in kb.symbols.values():
        assert f"- {symbol.id} (" in prompt
        assert not any(m.text_el in prompt or m.source in prompt for m in symbol.meanings)
    for word in ("positive", "negative", "luck", "fortune", "future", "past", "omen"):
        assert word not in prompt.lower().split()
    fields = json.dumps(detect.Run.model_json_schema()).lower()
    assert "meaning" not in fields and '"tone"' not in fields


def test_three_runs_share_one_cached_request(config):
    photos = [Photo("left", drawn_cup(), {}, []), Photo("above", drawn_cup(), {}, [])]
    run = {"shapes": [seen({"bird": 0.8}).model_dump()]}
    claude = FakeClaude(run, run, run)
    result = detect.detect(photos, KnowledgeBase().vision_vocabulary(), claude, config["detection"])
    assert result.shapes[0].runs_found == 3
    first, *others = claude.sent
    assert all(o["system"] == first["system"] and o["content"] == first["content"] for o in others)
    images = [b for b in first["content"] if b["type"] == "image"]
    assert len(images) == 4 and [("cache_control" in b) for b in images] == [False, False, False, True]
    assert "'left', contrast copy, 1600x1200" in text_of(first["content"])


def test_detect_command_through_the_real_sdk(api_server, tmp_path, capsys):
    for view in ("above", "left", "right", "saucer"):
        drawn_cup().save(tmp_path / f"{view}.jpg")
    shows = {"above": "whole_cup_from_above", "saucer": "saucer"}
    framing = {"photos": [{"view": v, "shows": shows.get(v, "inner_wall"), "problem": "none", "handle_clock": None}
                          for v in ("above", "left", "right", "saucer")]}
    run = json.dumps({"shapes": [seen({"bird": 0.8}).model_dump()]})
    api_server.requests.clear()
    api_server.replies = [(json.dumps(framing), "end_turn")] + [(run, "end_turn")] * 3
    out = tmp_path / "shapes.json"
    assert cli.main(["detect", str(tmp_path), "--out", str(out)]) == 0
    assert json.loads(out.read_text())["shapes"][0]["symbol"] == "bird"
    assert "1 και στις 3 ματιές" in capsys.readouterr().err
    assert len(api_server.requests) == 4
    schema = json.dumps(api_server.requests[1][0]["output_config"]["format"]["schema"])
    assert "nullable" not in schema and '"minimum"' not in schema
