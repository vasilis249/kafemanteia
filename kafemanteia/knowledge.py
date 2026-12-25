"""Load and validate the knowledge base in data/.

`vision_vocabulary()` is the only thing the SEEING step may use. It carries no meanings.
"""

import json
from functools import cached_property
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, model_validator

from . import ROOT

Zone = Literal["rim", "walls", "bottom", "handle", "saucer"]
Tone = Literal["positive", "negative", "neutral"]
Topic = Literal["death", "health", "pregnancy", "legal", "gambling"]  # gambling covers investments too

# Literal, visible features a shape can have. Some sourced meanings depend on them.
ATTRIBUTES = {
    "whole": "outline complete, no gap",
    "broken": "outline has a gap, or the shape is cracked or battered",
    "open": "drawn open (book, door, wings, hand, tail)",
    "closed": "drawn shut",
    "full": "filled, or a complete disc",
    "empty": "clearly hollow",
    "half": "only half of the shape is there",
    "points_up": "points towards the rim",
    "points_down": "points towards the bottom",
    "points_sideways": "points along the wall",
    "upright": "stands vertical",
    "diagonal": "lies slanted",
    "straight": "runs straight",
    "wavy": "runs in waves",
    "smooth": "even surface",
    "rough": "surface with bumps or ripples",
    "flying": "wings spread, in the air",
    "sitting": "at rest, wings folded",
    "running": "legs stretched as in a run",
    "aggressive": "jaws open or teeth showing",
    "leafless": "bare branches",
    "head_only": "only the head is visible",
    "crossed": "two of them crossing",
    "several": "two or more of the same shape together",
    "dots_around": "small dots surround it",
}


LEARNED = ROOT / "data" / "learned.json"  # from the owner's corrections, see evaluate.learn


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Source(Strict):
    id: str
    title: str
    author: str | None = None
    year: str | None = None
    url: str
    tier: Literal["academic", "book", "press", "popular site"]
    lineage: str  # sources that print the same text share a lineage and count once
    copy_of: str | None = None
    used_for: str
    note: str | None = None


class Meaning(Strict):
    text_el: str  # exact words of the source
    source: str
    tone: Tone
    kind: Literal["meaning", "advice"] = "meaning"
    zones: list[Zone] = []  # applies only in these zones; empty = anywhere
    attribute: str | None = None  # applies only with this visible feature; "unchecked" = condition we cannot test
    restricted: Topic | None = None  # recorded faithfully, never used in a reading

    @model_validator(mode="after")
    def _attribute_known(self):
        if self.attribute not in (None, "unchecked", *ATTRIBUTES):
            raise ValueError(f"unknown attribute {self.attribute}")
        return self


class Symbol(Strict):
    id: str
    name_el: str
    name_en: str
    visual: str
    visual_basis: Literal["editorial", "source"] = "editorial"
    lookalikes: list[str]
    status: Literal["sourced", "unverified"]
    source_urls: list[str]
    meanings: list[Meaning]


class Combination(Strict):
    symbols: list[str]  # "*" = any other symbol
    effect: Literal["meaning", "emphasis", "softens_negative"]
    text_el: str
    source: str
    tone: Tone = "neutral"
    restricted: Topic | None = None


class ZoneRule(Strict):
    timing: Literal["past", "present", "near_future"] | None = None
    life_area_el: str | None = None
    text: str
    source: str


class Convention(Strict):
    id: str
    title: str
    tradition: str
    usable: bool
    rules: dict[str, list[ZoneRule]]
    note: str | None = None


class KnowledgeBase:
    def __init__(self, folder: Path = ROOT / "data"):
        def read(name):
            return json.loads((folder / name).read_text(encoding="utf-8"))

        self.sources = {s["id"]: Source(**s) for s in read("sources.json")}
        self.symbols = {s["id"]: Symbol(**s) for s in read("symbols.json")}
        combos = read("combinations.json")
        self.combinations = [Combination(**c) for c in combos["supported"]]
        self.unsupported_combinations = combos["not_supported"]
        zones = read("zones.json")
        self.zones = zones["zones"]
        self.conventions = {c["id"]: Convention(**c) for c in zones["conventions"]}
        self.zone_gaps = zones["gaps"]
        self.learned = read("learned.json") if (folder / "learned.json").is_file() else {}
        self._check_references()

    def _check_references(self):
        for s in self.symbols.values():
            unknown = [x for x in s.lookalikes if x not in self.symbols] + [
                m.source for m in s.meanings if m.source not in self.sources
            ]
            if unknown:
                raise ValueError(f"{s.id}: unknown references {unknown}")
            if (s.status == "unverified") != (not s.meanings):
                raise ValueError(f"{s.id}: status does not match its meanings")
        for c in self.combinations:
            if any(x != "*" and x not in self.symbols for x in c.symbols) or c.source not in self.sources:
                raise ValueError(f"bad combination {c.symbols}")

    @cached_property
    def quotes(self) -> list[tuple[str, str, str]]:
        """Every (where, source id, exact quote) that the source checker must find online."""
        out = [(s.id, m.source, m.text_el) for s in self.symbols.values() for m in s.meanings]
        out += [("+".join(c.symbols), c.source, c.text_el) for c in self.combinations]
        out += [
            (f"zones:{c.id}", r.source, r.text)
            for c in self.conventions.values() for rules in c.rules.values() for r in rules
        ]
        return out

    def vision_vocabulary(self) -> list[dict]:
        """Names and looks only. Never add meanings, tones or sources here."""
        return [{
            "id": s.id, "name": s.name_en, "looks_like": s.visual,
            "easily_confused_with": list(dict.fromkeys(s.lookalikes + self.learned.get(s.id, {}).get("lookalikes", []))),
            "seen_as": self.learned.get(s.id, {}).get("examples", []),
        } for s in self.symbols.values()]
