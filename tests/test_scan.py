"""The key-free scanner in scan/. The browser code runs in Node; without Node those tests are skipped."""

import json
import random
import re
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest
from PIL import Image, ImageDraw, ImageFilter
from shapes import cup, shape

from kafemanteia.knowledge import ATTRIBUTES, KnowledgeBase
from kafemanteia.reading import forbidden_topics
from kafemanteia.strategy import interpret
from tools.build_scan import build

SCAN = Path(__file__).parent.parent / "scan"
KB, DATA, ABOUT = KnowledgeBase(), json.loads((SCAN / "data.json").read_text()), json.loads((SCAN / "net.json").read_text())
ZONES = ["rim", "walls", "bottom", "handle"]
needs_node = pytest.mark.skipif(not shutil.which("node"), reason="Node is not installed")


def node(job, value):
    done = subprocess.run(["node", Path(__file__).parent / "scan_run.js"], input=json.dumps({"job": job, "input": value}), text=True, capture_output=True, check=True)
    return json.loads(done.stdout)


def one(symbol, zone="walls", clock=9, attributes=(), id="s1", confidence=0.6, size="medium"):
    return dict(id=id, symbol=symbol, zone=zone, clock=None if zone == "bottom" else clock, attributes=list(attributes), confidence=confidence, size=size)


def test_page_data_is_built_from_the_knowledge_base():
    assert json.loads(json.dumps(build())) == DATA, "run: python tools/build_scan.py"


def test_restricted_meanings_never_reach_the_page():
    banned = {m.text_el for s in KB.symbols.values() for m in s.meanings if m.restricted}
    allowed = {m.text_el for s in KB.symbols.values() for m in s.meanings if not m.restricted}
    assert not {m["text"] for s in DATA["symbols"].values() for m in s["meanings"]} & (banned - allowed)


def test_seeing_knows_no_meanings():
    code = (SCAN / "see.js").read_text()
    assert "data." not in code.replace("data: m", "").replace("tell.js and data.json", "") and not re.search("[α-ωά-ώ]", code)
    assert set(ABOUT) == {"names", "layers"} and set(ABOUT["names"]) <= set(KB.symbols)
    assert (SCAN / "net.bin").stat().st_size == sum(int(np.prod(layer["shape"])) for layer in ABOUT["layers"])


def test_interpreting_never_gets_the_photo():
    assert not re.search("canvas|getImageData|groundMap|pixel", (SCAN / "tell.js").read_text())


def test_nothing_can_be_sent_away():
    page, code = (SCAN.parent / "app/index.html").read_text(), "".join(p.read_text() for p in SCAN.glob("*.js"))
    assert "connect-src 'self'" in page and "default-src 'none'" in page
    assert not re.search(r"https?://(?!www\.w3\.org)", code) and not re.search("localStorage|indexedDB|sendBeacon|method:", code)
    assert "entertainment only" in page and not (SCAN / "index.html").exists() and "Quick, Draw!" in page and "CC BY 4.0" in page


def test_every_greek_line_has_english():
    assert DATA["voice"].keys() == DATA["voice_en"].keys()
    meanings = [m for s in DATA["symbols"].values() for m in s["meanings"]] + DATA["combinations"]
    assert all(m["en"].strip() and not forbidden_topics(m["en"]) for m in meanings)
    extra = set(json.loads((SCAN / "meanings_en.json").read_text())) - {m["text"] for m in meanings}
    assert extra == {"_"}


@needs_node
def test_bad_photos_are_turned_away(tmp_path):
    def photo(name, change):
        picture = Image.open(SCAN.parent / "app/example-cup.jpg").convert("RGB").crop((230, 265, 890, 925)).resize((620, 620))
        (tmp_path / name).write_bytes(change(picture).convert("RGBA").tobytes())
        return node("problem", str(tmp_path / name))
    assert photo("good", lambda p: p) is None
    assert photo("dim", lambda p: p.point(lambda v: v * 0.5)) is None
    assert photo("dark", lambda p: p.point(lambda v: v * 0.22)) == "dark"
    assert photo("blur", lambda p: p.filter(ImageFilter.GaussianBlur(11))) == "blurry"
    assert photo("sky", lambda p: Image.new("RGB", p.size, (120, 160, 210))) == "nothing"


def test_our_lines_cover_what_the_page_can_name_and_stay_within_limits():
    voice = DATA["voice"]
    general = {k.split("@")[0].split("#")[0] for k in voice}
    assert general == {s for s in ABOUT["names"] if s != "path"}  # the path has no source, so it has no line
    for key, lines in voice.items():
        assert len(lines) == 2 and not forbidden_topics(" ".join(lines)), key


@needs_node
def test_same_result_as_the_python_rules(config):
    rng, cups = random.Random(4), []
    names = [s.id for s in KB.symbols.values() if not forbidden_topics(" ".join([s.name_el, *[m.text_el for m in s.meanings if not m.restricted]]))]
    assert len(KB.symbols) - len(names) <= 2  # the page leaves these out altogether
    for _ in range(150):
        cups.append([one(rng.choice([*names, "unclear"]), rng.choice(ZONES), rng.randint(1, 12), rng.sample(sorted(ATTRIBUTES), 2), f"s{i}", rng.choice([0.31, 0.42, 0.55, 0.68, 0.9]), rng.choice(["small", "medium", "large"])) for i in range(rng.randint(0, 8))])
    for shapes, js in zip(cups, node("interpret", cups), strict=True):
        py = interpret(cup(*[shape(s["id"], s["symbol"], s["confidence"], s["zone"], clock=s["clock"], size=s["size"], attributes=s["attributes"]) for s in shapes]), KB, config)
        assert [r["id"] for r in js["symbols"]] == [r.shape_id for r in py.symbols]
        assert [[m["text"] for m in r["meanings"]] for r in js["symbols"]] == [[m.text_el for m in r.meanings] for r in py.symbols]
        assert [r["timing"] for r in js["symbols"]] == [r.timing for r in py.symbols]
        assert (js["mood"], js["quiet"], js["tension"] is not None) == (py.mood, py.quiet_cup, bool(py.tensions))
        assert [(c["ids"], c["text"]) for c in js["combinations"]] == [(c.shape_ids, c.text_el) for c in py.combinations]


@needs_node
def test_every_symbol_in_every_place_gives_a_clean_reading():
    cups = [[one(s, z, 4, [a] if a else [])] for s in KB.symbols for z in ZONES for a in (None, "points_up", "points_down", "points_sideways", "straight", "upright")]
    for shapes, r in zip(cups, node("interpret", cups), strict=True):
        text = " ".join(s["text"] for s in r["sentences"])
        assert not forbidden_topics(text), (shapes, text)
        assert "undefined" not in text and "null" not in text and ".." not in text
        english = " ".join(s["text"] for s in r["english"])
        assert not forbidden_topics(english) and not re.search("[α-ωά-ώ]|undefined|null", english), english
        assert [s["ids"] for s in r["english"]] == [s["ids"] for s in r["sentences"]]
        for s in r["sentences"]:  # everything said about the drinker points back at a figure
            assert s["ids"] or "δεν ξεχώρισα" in s["text"] or "Δεν ξεχώρισα" in s["text"]


@needs_node
def test_places_follow_the_handle():
    up, right, left, middle = [310, 110], [510, 310], [110, 310], [310, 320]
    got = node("place", [[*up, 180], [*right, 180], [*left, 180], [*middle, 180], [*up, 0], [310, 50, 180]])
    assert got == [{"zone": "walls", "clock": 12}, {"zone": "walls", "clock": 3}, {"zone": "walls", "clock": 9}, {"zone": "bottom", "clock": None}, {"zone": "handle", "clock": 6}, {"zone": "rim", "clock": 12}]


def drawn_cup(tmp_path, draw, size=620, r=300, saucer=(120, 90, 70)):
    img = Image.new("RGBA", (size, size), saucer)
    pen, c = ImageDraw.Draw(img), size / 2
    pen.ellipse([c - r, c - r, c + r, c + r], fill=(240, 235, 225))
    draw(pen)
    path = tmp_path / "cup.raw"
    path.write_bytes(img.filter(ImageFilter.GaussianBlur(1.2)).tobytes())
    return {"file": str(path), "width": size, "height": size, "limit": 0.3}


@needs_node
def test_finds_the_cup(tmp_path):
    found = node("cup", drawn_cup(tmp_path, lambda pen: pen.ellipse([90, 90, 150, 150], fill=(90, 50, 25)), 240, 92))
    assert abs(found["x"] - 120) < 6 and abs(found["y"] - 120) < 6 and abs(found["r"] - 92) < 8


@needs_node
def test_sees_a_drawn_heart_and_nothing_on_clean_china(tmp_path):
    def heart(pen):
        t = np.linspace(0, 2 * np.pi, 80)
        pen.polygon([(430 + 2.6 * 16 * np.sin(a) ** 3, 300 - 2.6 * (13 * np.cos(a) - 5 * np.cos(2 * a) - 2 * np.cos(3 * a) - np.cos(4 * a))) for a in t], fill=(90, 50, 25))
        pen.ellipse([90, 360, 330, 560], fill=(90, 50, 25))
    seen = node("see", drawn_cup(tmp_path, heart))
    hearts = [s for s in seen if s["candidates"][0]["symbol"] == "heart"]
    assert hearts and abs(hearts[0]["x"] - 430) < 30 and hearts[0]["zone"] == "walls" and hearts[0]["clock"] in (2, 3, 4)
    assert node("see", drawn_cup(tmp_path, lambda pen: None)) == []


@needs_node
def test_marks_that_stand_out_are_asked_about_not_named(tmp_path):
    spots = node("wonder", drawn_cup(tmp_path, lambda pen: pen.ellipse([190, 287, 250, 343], fill=(90, 50, 25))))
    assert len(spots) == 1 and abs(spots[0]["x"] - 220) < 8 and abs(spots[0]["y"] - 315) < 8 and len(spots[0]["candidates"]) == 3
    page = (SCAN / "page.js").read_text()
    assert 'asked.map(s => settle(s, "unclear"))' in page  # "unclear" is never interpreted
