"""INTERPRETING. Plain code, no AI: turns detected shapes into sourced meanings."""

from collections import Counter
from typing import Literal

from pydantic import BaseModel

from .detect import Detection, Shape, hours_apart
from .knowledge import Convention, KnowledgeBase, Meaning, Tone

TIER_RANK = {"academic": 0, "book": 1, "press": 2, "popular site": 3}


class ChosenMeaning(BaseModel):
    text_el: str
    tone: Tone
    kind: Literal["meaning", "advice"]
    source: str
    zone_specific: bool


class Reading(BaseModel):
    """One symbol as the writer will get it."""

    shape_id: str
    symbol: str
    name_el: str
    name_en: str
    zone: str
    clock: int | None
    several: bool
    score: float
    emphasised: bool = False
    timing: Literal["past", "present", "near_future"] | None
    life_area_el: str | None
    meanings: list[ChosenMeaning]
    tension: Literal["none", "within_symbol"] = "none"


class CombinedMeaning(BaseModel):
    shape_ids: list[str]
    text_el: str
    tone: Tone
    source: str


class Row(BaseModel):
    """One line of the scoring table, for every detected shape."""

    shape_id: str
    symbol: str
    confidence: float
    size_weight: float
    zone_weight: float
    score: float
    outcome: str


class Strategy(BaseModel):
    symbols: list[Reading]
    combinations: list[CombinedMeaning]
    tensions: list[tuple[str, str]]  # shape ids whose meanings pull in opposite directions
    mood: Literal["bright", "mixed", "cautious", "calm"]
    quiet_cup: bool  # fewer usable symbols than the minimum
    convention: str
    table: list[Row]


def interpret(detection: Detection, kb: KnowledgeBase, config: dict) -> Strategy:
    convention = kb.conventions[config["strategy"]["zone_convention"]]
    if not convention.usable:
        raise ValueError(f"The zone convention '{convention.id}' is recorded for comparison only: {convention.note}")
    limits, weights = config["reading"], config["weights"]
    table, usable = [], []
    for shape in detection.shapes:
        size, zone = weights["size"][shape.size], weights["zone"][shape.zone]
        score = round(shape.confidence * size * zone, 3)
        meanings = choose_meanings(shape, kb) if shape.symbol != "unclear" else []
        row = Row(shape_id=shape.id, symbol=shape.symbol, confidence=shape.confidence, size_weight=size,
                  zone_weight=zone, score=score, outcome="")
        table.append(row)
        if shape.symbol == "unclear":
            row.outcome = "unclear: shown, not interpreted"
        elif not meanings:
            row.outcome = "no usable sourced meaning"
        else:
            usable.append((row, shape, meanings))
    usable.sort(key=lambda u: -u[0].score)

    chosen, taken = [], set()
    for row, shape, meanings in usable:
        if len(chosen) == limits["max_symbols"]:
            row.outcome = "weaker than the chosen ones"
        elif shape.symbol in taken:
            row.outcome = "same symbol already chosen"
        else:
            row.outcome = "chosen"
            taken.add(shape.symbol)
            chosen.append((shape, meanings, row.score))

    readings = [describe(shape, meanings, score, kb, convention) for shape, meanings, score in chosen]
    combinations = combine(readings, detection.shapes, kb, config)
    tensions = find_tensions(readings)
    return Strategy(
        symbols=readings, combinations=combinations, tensions=tensions,
        mood=overall_mood(readings, softened=any(len(c.shape_ids) == 1 for c in combinations)),
        quiet_cup=len(readings) < limits["min_symbols"], convention=convention.id,
        table=sorted(table, key=lambda r: -r.score),
    )


def choose_meanings(shape: Shape, kb: KnowledgeBase, most: int = 3) -> list[ChosenMeaning]:
    """Sourced, allowed meanings that fit the zone and the visible features.

    Order: made for this zone or feature, then better source, then the source's own order. The first meaning
    leads. If another one points the opposite way, it is kept, so that the disagreement stays visible.
    """
    fitting = [m for m in kb.symbols[shape.symbol].meanings if fits(m, shape)]
    fitting.sort(key=lambda m: (not (m.zones or m.attribute), m.kind == "advice", TIER_RANK[kb.sources[m.source].tier]))
    if not fitting:
        return []
    picked = fitting[:1]
    opposite = {"positive": "negative", "negative": "positive"}.get(picked[0].tone)
    picked += [m for m in fitting[1:] if m.tone == opposite][:1]
    other_lineages = [m for m in fitting if kb.sources[m.source].lineage != kb.sources[picked[0].source].lineage]
    for m in other_lineages + fitting:  # a second independent source comes before more of the same list
        if len(picked) < most and m not in picked:
            picked.append(m)
    return [ChosenMeaning(text_el=m.text_el, tone=m.tone, kind=m.kind, source=m.source, zone_specific=bool(m.zones)) for m in picked]


def fits(m: Meaning, shape: Shape) -> bool:
    if m.restricted or m.attribute == "unchecked":
        return False
    if m.zones and shape.zone not in m.zones:
        return False
    return m.attribute is None or m.attribute in shape.attributes


def describe(shape: Shape, meanings: list[ChosenMeaning], score: float, kb: KnowledgeBase, convention: Convention) -> Reading:
    symbol, rules = kb.symbols[shape.symbol], convention.rules.get(shape.zone, [])
    tones = {m.tone for m in meanings}
    return Reading(
        shape_id=shape.id, symbol=symbol.id, name_el=symbol.name_el, name_en=symbol.name_en, zone=shape.zone,
        clock=shape.clock, several="several" in shape.attributes, score=score,
        timing=next((r.timing for r in rules if r.timing), None),
        life_area_el=next((r.life_area_el for r in rules if r.life_area_el), None),
        meanings=meanings, tension="within_symbol" if {"positive", "negative"} <= tones else "none",
    )


def neighbours(a, b, tolerance: int) -> bool:
    return a.zone == b.zone and hours_apart(a.clock, b.clock) <= tolerance


def combine(readings: list[Reading], shapes: list[Shape], kb: KnowledgeBase, config: dict) -> list[CombinedMeaning]:
    """Only pairs that a source supports. At least one of the two must be a chosen symbol."""
    tolerance, chosen = config["strategy"]["neighbour_hours"], {r.shape_id: r for r in readings}
    found = []
    for rule in kb.combinations:
        first, second = rule.symbols
        if rule.effect == "softens_negative":  # holds for the whole cup, not only for neighbours
            found += [CombinedMeaning(shape_ids=[r.shape_id], text_el=rule.text_el, tone=rule.tone, source=rule.source)
                      for r in readings if r.symbol == first and any(leading_tone(x) == "negative" for x in readings)]
            continue
        for a in shapes:
            for b in shapes:
                if a.id == b.id or a.symbol != first or (second != "*" and b.symbol != second):
                    continue
                if not neighbours(a, b, tolerance) or not {a.id, b.id} & set(chosen):
                    continue
                if rule.effect == "emphasis":
                    if b.id in chosen:
                        chosen[b.id].emphasised = True
                elif not rule.restricted:
                    found.append(CombinedMeaning(shape_ids=[a.id, b.id], text_el=rule.text_el, tone=rule.tone, source=rule.source))
    return found


def leading_tone(r: Reading) -> Tone:
    return r.meanings[0].tone


def find_tensions(readings: list[Reading]) -> list[tuple[str, str]]:
    """The strongest hopeful symbol against the strongest warning one."""
    good = [r for r in readings if leading_tone(r) == "positive"]
    bad = [r for r in readings if leading_tone(r) == "negative"]
    return [(good[0].shape_id, bad[0].shape_id)] if good and bad else []


def overall_mood(readings: list[Reading], softened: bool = False) -> str:
    weight = Counter()
    for r in readings:
        weight[leading_tone(r)] += r.score
    good, bad = weight["positive"], 0 if softened else weight["negative"]
    if not good and not bad:
        return "calm"
    if good >= 2 * bad:
        return "bright"
    return "cautious" if bad >= 2 * good else "mixed"
