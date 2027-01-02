"""The customer page in app/: both languages, nothing sent away, and the consents the law asks for."""

import json
import re
from html.parser import HTMLParser
from pathlib import Path

APP = Path(__file__).parent.parent / "app"
PAGE, CODE = (APP / "index.html").read_text(), (APP / "app.js").read_text()
GREEK = json.loads(re.search(r"window\.EL = (\{.*\});", (APP / "el.js").read_text(), re.S)[1], object_pairs_hook=list)


class Words(HTMLParser):
    """Collects what the page translates: texts, alt and aria-label, outside scripts, styles and translate=no."""

    VOID = {"meta", "link", "img", "input", "br"}

    def __init__(self, html):
        super().__init__()
        self.open, self.found = [], set()
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        self.found |= {v for k, v in attrs if k in ("alt", "aria-label") and v}
        if tag not in self.VOID:
            self.open.append(tag in ("script", "style", "title") or ("translate", "no") in attrs)

    def handle_endtag(self, tag):
        self.open.pop()

    def handle_data(self, data):
        if data.strip() and not any(self.open):
            self.found.add(data.strip())


def shown():
    words = Words(PAGE).found | set(re.findall(r"\bt\('([^']+)'", CODE))
    for name in ("hist", "bad", "faq"):  # lists that the script turns into HTML
        block = re.search(rf"\$\('{name}'\)\.innerHTML=\[(.*?)\]\s*\.map", CODE, re.S)[1]
        for row in re.findall(r"\['([^']+)','([^']+)'", block):
            for text in row:
                words |= Words(text).found
    return words


def test_every_line_has_greek():
    greek = dict(GREEK)
    assert len(greek) == len(GREEK), "a line stands twice in el.js"
    assert not shown() - set(greek)
    assert all(v.strip() for v in greek.values())
    for en, el in GREEK:
        assert re.findall(r"\{\w+\}", en) == re.findall(r"\{\w+\}", el), en


def test_no_greek_line_is_left_over():
    # "Too dark." is made in the page from "Too dark" and a full stop
    assert {k for k, _ in GREEK} - shown() <= {"Too dark.", "Out of focus.", "Too far away.", "Rim cut off."}


def test_the_language_is_asked_on_opening():
    assert "if(!S.lang)$('lg').showModal()" in CODE and 'data-lang="el"' in PAGE and 'data-lang="en"' in PAGE


def test_entertainment_note_in_both_languages():
    assert "For entertainment only. No scientific basis." in CODE
    assert "διασκέδαση" in dict(GREEK)["For entertainment only. No scientific basis."]


def test_nothing_can_be_sent_away():
    rule = re.search(r'Content-Security-Policy" content="([^"]+)"', PAGE)[1]
    assert "default-src 'none'" in rule and "connect-src 'self'" in rule and "form-action 'none'" in rule and "http" not in rule
    assert not re.search(r"sendBeacon|XMLHttpRequest|WebSocket|fetch\(", CODE)
    assert not re.search(r'<(?:link|script|img)[^>]+(?:href|src)="http', PAGE) and "http" not in (APP / "fonts/fonts.css").read_text()


def test_the_page_does_not_say_how_readings_are_made():
    told = " ".join(shown())
    assert "Claude" not in told and "Anthropic" not in told
    assert [s for s in shown() if re.search(r"\bAI\b", s)] == [s for s in shown() if s.startswith("The app reads your photo on your own device.")]  # privacy policy only


def test_refunds_are_given_up_expressly():
    boxes = re.findall(r'<input type="checkbox"[^>]*>', PAGE)
    assert len(boxes) == 3 and not any("checked" in b for b in boxes)
    assert "!($('dok').checked&&$('dnow').checked)" in CODE  # two separate boxes, both needed
    assert "14-day right to cancel" in PAGE and "b.agreed" in CODE  # the confirmation repeats the exact words
    last = PAGE[PAGE.index('id="dcheck"'):PAGE.index('id="ddone"')]
    assert "<b>No refunds.</b>" in last and "cannot cancel" in last
    assert "rights that the law does not let you give up" in last  # a flat "no refunds" would itself break the law
    assert PAGE.count("No refunds") == 1 and "#dwarn" in CODE  # the confirmation repeats the warning


def test_legal_pages_exist_and_admit_missing_details():
    assert 'data-v="privacy"' in PAGE and 'data-v="terms"' in PAGE and PAGE.count('class="note draft"') == 2
    assert "Object.values(OWNER).every(Boolean)" in CODE
    assert "Quick, Draw!" in PAGE and "CC BY 4.0" in PAGE


def test_nothing_is_bought_before_the_confirm_screen():
    assert PAGE.index('id="dask"') < PAGE.index('id="dcheck"') < PAGE.index('id="ddone"') and PAGE.count("data-cancel") == 1
    submit = CODE[CODE.index("$('df').onsubmit"):CODE.index("$('dyes').onclick")]
    assert "S.credits" not in submit and "S.life" not in submit
    assert "if(!TEST)return step('dshut')" in CODE  # without ?test no reading is handed out


def test_one_free_reading_per_device():
    wipe = CODE[CODE.index("$('wipe').onclick"):].split("\n", 1)[0]
    assert "removeItem(KEY)" in wipe and "FREE" not in wipe  # deleting the data does not bring it back
    assert "one free reading" in PAGE and "A mark that the free reading has been used" in PAGE
