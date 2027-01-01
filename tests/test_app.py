"""The customer page in app/: every line it shows exists in Greek."""

import json
import re
from html.parser import HTMLParser
from pathlib import Path

APP = Path(__file__).parent.parent / "app"
PAGE = (APP / "index.html").read_text()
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
    words = Words(PAGE).found | set(re.findall(r"\bt\('([^']+)'", PAGE))
    for name in ("hist", "bad", "faq"):  # lists that the script turns into HTML
        block = re.search(rf"\$\('{name}'\)\.innerHTML=\[(.*?)\]\s*\.map", PAGE, re.S)[1]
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
    assert "if(!S.lang)$('lg').showModal()" in PAGE and 'data-lang="el"' in PAGE and 'data-lang="en"' in PAGE


def test_entertainment_note_in_both_languages():
    assert "For entertainment only. No scientific basis." in PAGE
    assert "διασκέδαση" in dict(GREEK)["For entertainment only. No scientific basis."]
