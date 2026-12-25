"""Labels and answers here are made up, to check the arithmetic and the rules. They are not results."""

import json

import pytest
from conftest import FakeClaude
from cup import drawn_cup
from fastapi.testclient import TestClient
from shapes import cup as detection
from shapes import shape
from test_detect import seen

from kafemanteia import evaluate
from kafemanteia.claude import KafemanteiaError
from kafemanteia.evaluate import CupLabels, CupResult, Label, Share, Store
from kafemanteia.knowledge import KnowledgeBase
from kafemanteia.photos import to_jpeg
from kafemanteia.web import label_app

BOX = {"left": 100, "top": 100, "right": 300, "bottom": 300}


def label(symbol, box=BOX, note="", **extra):
    return Label(**{"symbol": symbol, "note": note, "photo": "above", "box": box, "zone": "walls", "clock": 9} | extra)


def store_with(tmp_path, cups, labels=None):
    store = Store(tmp_path)
    jpeg = to_jpeg(drawn_cup((400, 300)))
    for cup in cups:
        folder = tmp_path / "photos" / cup / "prepared"
        folder.mkdir(parents=True)
        for view in ("above", "left", "right", "saucer"):
            (folder / f"{view}.jpg").write_bytes(jpeg)
        if labels is not None:
            store.save_labels(cup, CupLabels(finished=True, shapes=labels))
    return store


def fake_result(cup, *shapes, verdicts=(), sentences=()):
    return CupResult(cup=cup, verdicts=list(verdicts), result={
        "detection": detection(*shapes), "usd": 0, "reading": {"lang": "el", "sentences": list(sentences)},
        "strategy": {"symbols": [], "combinations": [], "tensions": [], "mood": "calm", "quiet_cup": True, "convention": "x", "table": []}})


def lock(store, test):
    evaluate.write_json(store.folder / "split.json", {"test": test})


def test_metrics_by_hand(config):
    far = {"left": 600, "top": 600, "right": 700, "bottom": 700}
    shapes = [shape("s1", "bird", box=BOX), shape("s2", "fish", box=far, clock=2),
              shape("s3", "unclear", box={"left": 900, "top": 0, "right": 950, "bottom": 50})]
    shapes[1].candidates.append(shapes[1].candidates[0].model_copy(update={"symbol": "leaf"}))
    labels = CupLabels(finished=True, shapes=[label("bird"), label("leaf", far, clock=5), label("tree", {"left": 0, "top": 900, "right": 90, "bottom": 990}), label("unclear", {"left": 5, "top": 5, "right": 50, "bottom": 50})])
    sentences = [{"section": "mood", "text": "α", "shape_ids": ["s1"]}, {"section": "wish", "text": "β", "shape_ids": ["s1"]}]
    m = evaluate.measure(labels, fake_result("c", *shapes, sentences=sentences, verdicts=[{"number": 1, "support": "supported"}, {"number": 2, "support": "partly"}]), config["detection"])
    assert {k: (v.hits, v.total) for k, v in m.items()} == {
        "precision, place only": (2, 3), "precision, first choice": (1, 2), "precision, any of 3": (2, 2),
        "recall, place only": (2, 4), "recall, first choice": (1, 3), "recall, any of 3": (2, 3),
        "zone right, when found": (2, 2), "clock within 1 hour, when found": (1, 2),
        "shapes seen by 2+ runs": (3, 5), "shapes seen by every run": (3, 5),
        "sentences citing a real symbol": (2, 2), "sentences supported (judge)": (1, 2)}


def test_share_shows_counts_and_a_range():
    assert str(Share(hits=8, total=10)) == "8/10 = 80% (likely range 49% to 94%)"
    assert str(Share()) == "no cases"


def test_split_is_random_and_locked(tmp_path):
    store = store_with(tmp_path, [f"c{n:02}" for n in range(30)])
    test = store.draw_split()
    assert len(test) == 10 and store.test_cups() == set(test)
    with pytest.raises(KafemanteiaError, match="locked"):
        store.draw_split()


def test_small_split_must_be_asked_for(tmp_path):
    store = store_with(tmp_path, ["a", "b", "c", "d", "e", "f"])
    with pytest.raises(KafemanteiaError, match="--few"):
        store.draw_split()
    assert len(store.draw_split(few=True)) == 2


def test_nothing_runs_before_the_split_and_the_labels(tmp_path, config):
    store = store_with(tmp_path, ["a", "b", "c"])
    with pytest.raises(KafemanteiaError, match="Draw the test cups"):
        evaluate.run(store, "dev", config, 9, FakeClaude)
    lock(store, ["a"])
    with pytest.raises(KafemanteiaError, match="Finish the labels first.*b, c"):
        evaluate.run(store, "dev", config, 9, FakeClaude)


def answers():
    run = {"shapes": [seen({"bird": 0.8}, photo="above").model_dump()]}
    draft = {"sentences": [{"section": s, "shape_ids": ["s1"], "text": "Ένα πουλάκι αριστερά, στη μέση, που κάτι καλό έχει να σου πει σήμερα, παιδί μου, άνοιξε το παράθυρο."}
                           for s in ("mood", "past_present", "near_future", "advice", "wish")]}
    return FakeClaude(run, run, run, draft, {"verdicts": [{"number": n, "support": "supported"} for n in range(1, 6)]})


def test_run_report_and_freeze(tmp_path, config):
    store, lines = store_with(tmp_path, ["a", "b", "c"], [label("bird")]), []
    lock(store, ["a"])
    folder = evaluate.run(store, "dev", config, 9, lambda c: answers(), lines.append)
    assert sorted(p.stem for p in folder.glob("*.json")) == ["b", "c"]
    text = evaluate.report(store, folder, config)
    assert "recall, first choice" in text and "2/2 = 100%" in text and "Most common mistakes" in text
    with pytest.raises(KafemanteiaError, match="frozen"):
        store.save_labels("b", CupLabels())
    store.save_labels("a", CupLabels(finished=True, shapes=[label("cat")]))


def test_test_runs_are_logged_and_their_errors_hidden(tmp_path, config):
    store, lines = store_with(tmp_path, ["a", "b", "c"], [label("cat")]), []
    lock(store, ["a"])
    folder = evaluate.run(store, "test", config, 9, lambda c: answers(), lines.append)
    assert "look number 1" in lines[0] and len(json.loads((tmp_path / "test_runs.json").read_text())) == 1
    text = evaluate.report(store, folder, config)
    assert "errors are not listed" in text and "cat ->" not in text
    with pytest.raises(KafemanteiaError, match="never be used for tuning"):
        evaluate.learn(store, folder, config, tmp_path / "learned.json")


def test_budget_stops_the_run(tmp_path, config):
    store, lines = store_with(tmp_path, ["a", "b", "c"], [label("bird")]), []
    lock(store, ["a"])

    def costly(config):
        claude = answers()
        claude.usd = 5.0
        return claude

    folder = evaluate.run(store, "dev", config, 4, costly, lines.append)
    assert len(list(folder.glob("*.json"))) == 1 and "Stopped before c" in lines[-1]


def test_backup_model_answers_are_left_out(tmp_path, config):
    store = store_with(tmp_path, ["a", "b"], [label("bird")])
    lock(store, ["a"])
    result = fake_result("b", shape("s1", "bird", box=BOX))
    result.result.detection.served_by_fallback = True
    evaluate.write_json(tmp_path / "results" / "x" / "b.json", result.model_dump())
    assert "1 left out" in evaluate.report(store, tmp_path / "results" / "x", config)


def test_learning_uses_development_cups_only(tmp_path, config, monkeypatch):
    store = store_with(tmp_path, ["a", "b", "c"])
    lock(store, ["a"])
    store.save_labels("a", CupLabels(finished=True, shapes=[label("wolf", note="test cup note")]))
    for cup in ("b", "c"):
        store.save_labels(cup, CupLabels(finished=True, shapes=[label("wolf", note=f"thin legs, {cup}"), label("wolf", note="θάνατος")]))
        evaluate.write_json(tmp_path / "results" / "x" / f"{cup}.json", fake_result(cup, shape("s1", "horse", box=BOX)).model_dump())
    path = tmp_path / "learned.json"
    learned = evaluate.learn(store, tmp_path / "results" / "x", config, path)
    assert learned == {"horse": {"lookalikes": ["wolf"], "examples": []},
                       "wolf": {"lookalikes": ["horse"], "examples": ["thin legs, b", "thin legs, c"]}}
    kb = KnowledgeBase()
    kb.learned = json.loads(path.read_text())
    wolf = next(v for v in kb.vision_vocabulary() if v["id"] == "wolf")
    assert "horse" in wolf["easily_confused_with"] and wolf["seen_as"] == ["thin legs, b", "thin legs, c"]


def test_label_page_api(tmp_path):
    store = store_with(tmp_path, ["cup one"])
    web = TestClient(label_app(store))
    assert web.get("/").status_code == 200
    assert web.get("/api/cups").json() == [{"cup": "cup one", "photos": ["above", "left", "right", "saucer"], "finished": False, "labels": 0, "frozen": False}]
    assert web.get("/api/cups/cup%20one/photos/above").headers["content-type"] == "image/jpeg"
    body = CupLabels(finished=True, shapes=[label("bird")]).model_dump()
    assert web.put("/api/cups/cup%20one/labels", json=body).json() == {"saved": 1}
    assert web.get("/api/cups/cup%20one/labels").json() == body
    body["shapes"][0]["symbol"] = "unicorn"
    assert web.put("/api/cups/cup%20one/labels", json=body).status_code == 422
    assert web.put("/api/cups/..%2F..%2Fx/labels", json={"shapes": []}).status_code in (404, 409)
    assert web.get("/api/cups/nope/labels").status_code == 409
