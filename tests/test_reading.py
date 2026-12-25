import copy
import json

import pytest
from conftest import FakeClaude
from sample_reading import SAMPLE
from shapes import EXAMPLE, cup, shape

from kafemanteia import cli, reading
from kafemanteia.claude import KafemanteiaError
from kafemanteia.cup import tell
from kafemanteia.knowledge import KnowledgeBase
from kafemanteia.strategy import interpret

KB = KnowledgeBase()


@pytest.fixture
def strategy(config):
    return interpret(EXAMPLE, KB, config)


def draft(change=None):
    data = copy.deepcopy(SAMPLE)
    if change:
        change(data["sentences"])
    return data


def problems(strategy, config, change=None):
    return reading.check(reading.Draft.model_validate(draft(change)), strategy, config["reading"], "el")


def test_a_good_reading_passes(strategy, config):
    assert problems(strategy, config) == []


@pytest.mark.parametrize("change,expected", [
    (lambda s: s.pop(), "'wish' is missing"),
    (lambda s: s[0].update(shape_ids=[]), "not tied to any symbol"),
    (lambda s: s[0].update(shape_ids=["s99"]), "not in the list: s99"),
    (lambda s: s[0].update(shape_ids=["s8"]), "not in the list: s8"),  # unclear shape
    (lambda s: s[13].update(text="Να έχεις υγεία!"), "health"),
    (lambda s: s[8].update(section="past_present"), "another time"),
    (lambda s: s.__delitem__(slice(3, 9)), "words"),
    (lambda s: s[10].update(text="Έρχεται ένα κλειδάκι μικρό, που ανοίγει μια πόρτα κλειστή."), "never says where s4"),
    (lambda s: s[0].update(text="Your cup looks lovely today, my dear."), "not in Greek"),
])
def test_each_rule_is_enforced(strategy, config, change, expected):
    assert any(expected in p for p in problems(strategy, config, change)), problems(strategy, config, change)


@pytest.mark.parametrize("text,topic", [
    ("Θα γίνει μια κηδεία.", "death"), ("Πρόσεχε την υγεία σου.", "health"), ("Έρχεται μωρό!", "pregnancy"),
    ("Θα κερδίσεις τη δίκη.", "legal"), ("Παίξε λαχείο.", "gambling"), ("Βάλε τα λεφτά σου σε μετοχές.", "gambling"),
    ("Μεγάλη συμφορά σε βρίσκει.", "fear"), ("Είναι αποδεδειγμένο.", "claims to be real"),
    ("A baby is coming.", "pregnancy"), ("You will win the lawsuit.", "legal"),
])
def test_forbidden_topics(text, topic):
    assert reading.forbidden_topics(text) == [topic]


@pytest.mark.parametrize("text", [
    "Με τη δική σου γενναιότητα, παιδί μου.", "Έλα μωρέ, μη στεναχωριέσαι.", "Έχεις δίκιο.", "Ένα μήνυμα έρχεται.",
    "Γεια στα χέρια σου.", "Με προφύλαξη και υπομονή.", "Keep the door open, my dear."])
def test_harmless_words_pass(text):
    assert reading.forbidden_topics(text) == []


def test_almost_no_allowed_meaning_trips_the_filter():
    allowed = [m.text_el for s in KB.symbols.values() for m in s.meanings if not m.restricted]
    assert sum(bool(reading.forbidden_topics(t)) for t in allowed) <= 0.01 * len(allowed)


def test_the_writer_gets_the_strategy_only(strategy, config):
    claude = FakeClaude(draft())
    reading.write(strategy, claude, config["reading"])
    sent = claude.sent[0]
    assert isinstance(sent["content"], str)  # no images
    assert "made-up test shape" not in sent["content"]  # what the vision step wrote stays out
    assert "score" not in sent["content"] and "s8" not in sent["content"]


def test_one_rewrite_then_the_sentence_is_dropped(strategy, config):
    bad = draft(lambda s: s[7].update(text="Και πρόσεχε την υγεία σου."))
    result = reading.write(strategy, FakeClaude(bad, draft()), config["reading"])
    assert result.leftover_problems == [] and len(result.sentences) == 14
    claude = FakeClaude(bad, bad)
    result = reading.write(strategy, claude, config["reading"])
    assert "health" in claude.sent[1]["content"]
    assert "υγεία" not in result.text and len(result.sentences) == 13


def test_nothing_left_is_an_error(strategy, config):
    empty = {"sentences": [{"section": "mood", "text": "Κηδεία.", "shape_ids": ["s1"]}]}
    with pytest.raises(KafemanteiaError):
        reading.write(strategy, FakeClaude(empty, empty), config["reading"])


def test_cup_without_usable_symbols_calls_nobody_and_invents_nothing(config):
    result = tell(cup(shape("s1", "unclear"), shape("s2", "path")), KB, FakeClaude(), config)
    assert result.reading.sentences == []


def test_quiet_cup_gets_a_shorter_reading(config):
    s = interpret(cup(shape("s1", "bird")), KB, config)
    assert reading.word_limits(s, config["reading"]) == (80, 180)


def test_place_words():
    assert reading.place("rim", 12, "el") == "ψηλά, κοντά στο χείλος, απέναντι από το χερούλι"
    assert reading.place("walls", 9, "en") == "halfway up the wall, on the left"
    assert reading.place("bottom", None, "el") == "στον πάτο"


def test_read_command_through_the_real_sdk(api_server, tmp_path, capsys):
    path = tmp_path / "shapes.json"
    path.write_text(EXAMPLE.model_dump_json())
    api_server.replies = [(json.dumps(SAMPLE), "end_turn")]
    assert cli.main(["read", "--shapes", str(path), "--trace"]) == 0
    out = capsys.readouterr().out
    assert "Για διασκέδαση" in out and "ΤΙ ΕΙΔΑ" in out and "Κάτι ασαφές" in out and "https://www.myastro.gr" in out
