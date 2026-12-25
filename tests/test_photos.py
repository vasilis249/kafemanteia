import io

import pytest
from conftest import FakeClaude
from cup import drawn_cup
from PIL import Image, ImageEnhance, ImageFilter

from kafemanteia import cli, photos


def as_bytes(image, fmt="JPEG", **extra):
    out = io.BytesIO()
    image.save(out, fmt, **extra)
    return out.getvalue()


@pytest.fixture(scope="module")
def cup():
    return drawn_cup((1200, 900))


def problems(image, config, **extra):
    return photos.load("above", as_bytes(image, **extra), config["photos"]).problems


def test_good_photo_passes_in_every_format(cup, config):
    for fmt in ("JPEG", "PNG", "HEIF", "WEBP"):
        assert problems(cup, config, fmt=fmt) == [], fmt


def test_bad_photos_are_rejected_with_the_right_reason(cup, config):
    assert problems(cup.filter(ImageFilter.GaussianBlur(6)), config) == ["blurry"]
    assert problems(ImageEnhance.Brightness(cup).enhance(0.3), config) == ["too_dark"]
    assert problems(ImageEnhance.Brightness(cup).enhance(1.9), config) == ["too_bright"]
    assert problems(cup.resize((400, 300)), config) == ["too_small"]
    assert photos.load("above", b"not a photo", config["photos"]).problems == ["unreadable"]


def test_every_problem_says_how_to_retake(config):
    for problem in photos.RETAKE:
        photo = photos.Photo("left", Image.new("RGB", (9, 9)), {}, [problem])
        assert all(len(photos.advice(photo, lang)[0]) > 20 for lang in ("el", "en"))


def test_rotation_is_applied_and_location_removed(cup, config):
    exif = Image.Exif()
    exif[0x0112] = 6  # phone held upright
    exif.get_ifd(0x8825)[2] = (37.0, 58.0, 0.0)  # GPS latitude
    raw = as_bytes(cup, exif=exif)
    assert Image.open(io.BytesIO(raw)).getexif().get_ifd(0x8825)
    photo = photos.load("above", raw, config["photos"])
    assert photo.image.height > photo.image.width
    for jpeg in (photo.jpeg, photo.contrast_jpeg):
        assert not dict(Image.open(io.BytesIO(jpeg)).getexif())


def test_large_photo_is_shrunk_to_what_the_model_sees(config):
    limits = config["photos"]
    assert photos.resized_size(1920, 1080, 1568, 1568) == (1456, 819)  # examples from the API guide
    assert photos.resized_size(1075, 1520, 1568, 1568) == (924, 1307)
    photo = photos.load("above", as_bytes(drawn_cup((2800, 2100))), limits)
    assert photo.image.size == photos.resized_size(2800, 2100, limits["max_edge_px"], limits["max_visual_tokens"])


def test_contrast_copy_keeps_size_and_raises_contrast(cup):
    flat = ImageEnhance.Contrast(cup).enhance(0.3)
    copy = photos.contrast_copy(flat)
    assert copy.size == flat.size
    assert photos.measure(copy)["sharpness"] > photos.measure(flat)["sharpness"]


@pytest.mark.parametrize("clock", [3, 9, 12])
def test_handle_is_turned_to_six(clock):
    turned = photos.rotate_handle_to_six(drawn_cup((900, 900), handle_clock=clock), clock)
    w, h = turned.size
    assert turned.getpixel((w // 2, h // 2 + int(900 * 0.36 * 1.15)))[0] > 225  # handle colour, at the bottom
    assert turned.getpixel((w // 2, h // 2 - int(900 * 0.36 * 1.15)))[0] < 210


def framing(view, shows, problem="none", clock=None):
    return {"view": view, "shows": shows, "problem": problem, "handle_clock": clock}


def test_framing_problems(cup, config):
    views = ["above", "left", "right", "saucer"]
    loaded = [photos.load(v, as_bytes(cup), config["photos"]) for v in views]
    photos.check_framing(loaded, FakeClaude({"photos": [
        framing("above", "whole_cup_from_above", "cut_off", 6), framing("left", "whole_cup_from_above"),
        framing("right", "something_else"), framing("saucer", "saucer"),
    ]}), config["photos"])
    assert [p.problems for p in loaded] == [["cut_off"], ["wrong_view"], ["not_a_cup"], []]


def test_the_set_needs_four_photos_with_one_from_above():
    assert photos.missing_views(["left", "right", "handle", "opposite"]) == "above"
    assert photos.missing_views(["above", "left", "right"]) == "count"
    assert photos.missing_views(["above", "left", "right", "saucer"]) is None


def test_check_command(cup, tmp_path, capsys):
    for view in ("above", "left", "right"):
        cup.save(tmp_path / f"{view}.jpg")
    cup.filter(ImageFilter.GaussianBlur(6)).save(tmp_path / "Saucer.JPG")
    before = {p: p.read_bytes() for p in tmp_path.iterdir()}
    assert cli.main(["check", str(tmp_path), "--no-framing"]) == 1
    out = capsys.readouterr().out
    assert "θολή" in out and out.count("καλή") == 3
    cup.save(tmp_path / "Saucer.JPG")
    before[tmp_path / "Saucer.JPG"] = (tmp_path / "Saucer.JPG").read_bytes()
    assert cli.main(["check", str(tmp_path), "--no-framing"]) == 0
    assert {p: p.read_bytes() for p in tmp_path.iterdir()} == before  # originals untouched, nothing added


def test_turning_the_photo_keeps_it_within_the_model_limits(config):
    limits = config["photos"]
    photo = photos.load("above", as_bytes(drawn_cup((2800, 2100), handle_clock=10)), limits)
    photos.check_framing([photo], FakeClaude({"photos": [framing("above", "whole_cup_from_above", clock=10)]}), limits)
    size = photo.image.size
    assert size == photos.resized_size(*size, limits["max_edge_px"], limits["max_visual_tokens"])
