import json
import time

import pytest
from conftest import FakeClaude
from cup import drawn_cup
from fastapi.testclient import TestClient
from sample_reading import SAMPLE
from shapes import EXAMPLE
from test_photos import as_bytes, framing

from kafemanteia import cli
from kafemanteia.claude import KafemanteiaError
from kafemanteia.web import cup_app

VIEWS = ("above", "left", "right", "saucer")
GOOD = as_bytes(drawn_cup((1200, 900)))
FRAMED = {"photos": [framing(v, {"above": "whole_cup_from_above", "saucer": "saucer"}.get(v, "inner_wall")) for v in VIEWS]}
# Three identical made-up runs that merge back into shapes.EXAMPLE.
RUN = {"shapes": [{k: v for k, v in s.model_dump().items() if k not in ("id", "symbol", "confidence", "runs_found")}
                  | {"box": {"left": n * 100, "top": 0, "right": n * 100 + 90, "bottom": 90}} for n, s in enumerate(EXAMPLE.shapes)]}


def reading_for(content):
    """The hand-written sample, with its ids moved to the ids this run handed out."""
    given = {s["name"]: s["id"] for s in json.loads(content)["symbols"]}
    ids = {"s1": given["Πουλί"], "s2": given["Βουνό"], "s3": given["Άγκυρα"], "s4": given["Κλειδί"], "s5": given["Γάτα"]}
    return {"sentences": [s | {"shape_ids": [ids[i] for i in s["shape_ids"]]} for s in SAMPLE["sentences"]]}


def visitor(config, tmp_path, *answers):
    app = cup_app(config, "123456", lambda c: FakeClaude(*answers), kept=tmp_path / "kept")
    app.state.wrong_guess_seconds = 0
    return app, TestClient(app)


def upload(web, views=VIEWS, photo=GOOD):
    cup = web.post("/api/cups", json={}).json()["id"]
    return cup, [web.put(f"/api/cups/{cup}/photos/{v}", content=photo).json()["problems"] for v in views]


def wait(web, cup):
    for _ in range(400):
        answer = web.get(f"/api/cups/{cup}").json()
        if answer["stage"] in ("done", "error", "retake"):
            return answer
        time.sleep(0.02)
    raise AssertionError("still working")


def test_nothing_works_without_the_passcode(config, tmp_path):
    _, web = visitor(config, tmp_path)
    assert web.get("/").status_code == 200
    assert web.post("/api/cups", json={}).status_code == 401
    assert web.post("/api/sign-in", json={"guess": "000000"}).status_code == 403
    assert web.post("/api/cups", json={}).status_code == 401
    assert web.post("/api/sign-in", json={"guess": "123456"}).status_code == 200
    assert web.post("/api/cups", json={}).status_code == 200


@pytest.fixture
def signed_in(config, tmp_path):
    def make(*answers):
        app, web = visitor(config, tmp_path, *answers)
        web.post("/api/sign-in", json={"guess": "123456"})
        return app, web
    return make


def test_a_cup_from_photos_to_reading(signed_in, tmp_path):
    app, web = signed_in(FRAMED, RUN, RUN, RUN, reading_for)
    cup, problems = upload(web)
    assert problems == [[], [], [], []]
    assert web.post(f"/api/cups/{cup}/read", json={}).status_code == 200
    answer = wait(web, cup)
    assert answer["stage"] == "done", answer
    assert "Για διασκέδαση" in answer["answer"]["note"] and "άγκυρα" in answer["answer"]["text"]
    assert {"Πουλί", "Κάτι ασαφές"} <= {s["name"] for s in answer["answer"]["saw"]}
    assert app.state.cups[cup].photos == {}  # gone from memory
    assert not (tmp_path / "kept").exists()  # and never on disk


def test_photos_are_kept_only_when_asked(signed_in, tmp_path):
    _, web = signed_in(FRAMED, RUN, RUN, RUN, reading_for)
    cup, _ = upload(web)
    web.post(f"/api/cups/{cup}/read", json={"keep_photos": True})
    wait(web, cup)
    assert sorted(p.name for p in (tmp_path / "kept").rglob("*.jpg")) == ["above.jpg", "left.jpg", "right.jpg", "saucer.jpg"]


@pytest.mark.parametrize("error,shown", [(KafemanteiaError("No API key found."), "No API key found."), (RuntimeError("secret detail"), "")])
def test_a_crash_still_clears_the_photos(signed_in, error, shown):
    app, web = signed_in(error)
    cup, _ = upload(web)
    web.post(f"/api/cups/{cup}/read", json={})
    assert wait(web, cup) == {"stage": "error", "answer": {"error": shown}}
    assert app.state.cups[cup].photos == {}


def test_bad_photos_and_missing_photos(signed_in):
    _, web = signed_in()
    cup, problems = upload(web, ["above", "left"], b"not a photo")
    assert all("δεν ανοίγει" in p[0] for p in problems)
    assert web.post(f"/api/cups/{cup}/read", json={}).status_code == 422


def test_badly_framed_photo_is_asked_for_again(signed_in):
    cut = {"photos": [FRAMED["photos"][0] | {"problem": "cut_off"}] + FRAMED["photos"][1:]}
    app, web = signed_in(cut)
    cup, _ = upload(web)
    web.post(f"/api/cups/{cup}/read", json={})
    answer = wait(web, cup)
    assert answer["stage"] == "retake" and list(answer["answer"]) == ["above"]
    assert set(app.state.cups[cup].photos) == {"left", "right", "saucer"}  # the good ones stay
    assert web.put(f"/api/cups/{cup}/photos/above", content=GOOD).json() == {"problems": []}


def test_old_cups_are_forgotten(signed_in):
    app, web = signed_in()
    old, _ = upload(web, ["above"])
    app.state.cups[old].touched -= 3600
    assert web.get(f"/api/cups/{old}").status_code == 404 and old not in app.state.cups


def test_read_command_from_photos_through_the_real_sdk(api_server, tmp_path, capsys):
    folder = tmp_path / "cup"
    folder.mkdir()
    for view in VIEWS:
        (folder / f"{view}.jpg").write_bytes(GOOD)
    api_server.requests.clear()
    api_server.replies = [(json.dumps(FRAMED), "end_turn")] + [(json.dumps(RUN), "end_turn")] * 3 + [
        lambda body: (json.dumps(reading_for(body["messages"][0]["content"])), "end_turn")]
    assert cli.main(["read", str(folder)]) == 0
    printed = capsys.readouterr()
    assert "άγκυρα" in printed.out and "έως 30 ημέρες" in printed.err
    bodies = [body for body, _ in api_server.requests]
    assert len(bodies) == 5 and bodies[1] == bodies[2] == bodies[3]
    assert "image" not in json.dumps(bodies[4]["messages"])  # the writer gets no photos
    assert sorted(p.name for p in folder.iterdir()) == sorted(f"{v}.jpg" for v in VIEWS)
