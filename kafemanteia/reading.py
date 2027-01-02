"""Writes the reading from the strategy result, then checks it with plain code.

The writer never sees the photos or the raw shapes.
"""

import json
import re
import unicodedata
from typing import Literal

from pydantic import BaseModel

from .claude import Claude, KafemanteiaError
from .detect import Shape
from .knowledge import KnowledgeBase
from .strategy import Strategy

Section = Literal["mood", "past_present", "near_future", "advice", "wish"]
SECTIONS = ("mood", "past_present", "near_future", "advice", "wish")
TIMES = {"past_present": {"past", "present", None}, "near_future": {"near_future", None}}

NOTE = {
    "el": "Για διασκέδαση. Η καφεμαντεία είναι λαϊκή παράδοση, δεν προβλέπει το μέλλον.",
    "en": "For entertainment. Coffee cup reading is folklore; it does not predict the future.",
}
SILENT = {
    "el": "Το φλιτζάνι σου σήμερα είναι πολύ ήσυχο, παιδί μου. Δεν ξεχώρισα κανένα σχήμα που να ξέρω τι λέει, και δεν θα σου βγάλω λόγια από το μυαλό μου. Ξαναβγάλε φωτογραφίες με περισσότερο φως ή πιες άλλον έναν.",
    "en": "Your cup is very quiet today, my dear. I found no shape that I know how to read, and I will not make things up. Take the photos again in better light, or have another coffee.",
}

ZONE_TEXT = {
    "rim": {"el": "ψηλά, κοντά στο χείλος", "en": "high up, near the rim"},
    "walls": {"el": "στη μέση του τοιχώματος", "en": "halfway up the wall"},
    "bottom": {"el": "στον πάτο", "en": "at the bottom"},
    "handle": {"el": "δίπλα στο χερούλι", "en": "next to the handle"},
    "saucer": {"el": "στο πιατάκι", "en": "on the saucer"},
}
SIDES = [
    ({5, 6, 7}, {"el": "από τη μεριά του χερουλιού", "en": "on the handle side"}),
    ({8, 9, 10}, {"el": "αριστερά", "en": "on the left"}),
    ({11, 12, 1}, {"el": "απέναντι από το χερούλι", "en": "opposite the handle"}),
    ({2, 3, 4}, {"el": "δεξιά", "en": "on the right"}),
]


def place(zone: str, clock: int | None, lang: str) -> str:
    where = ZONE_TEXT[zone][lang]
    if clock is None or zone in ("handle", "saucer"):
        return where
    return f"{where}, {next(text[lang] for hours, text in SIDES if clock in hours)}"


class Sentence(BaseModel):
    section: Section
    text: str
    shape_ids: list[str]


class Draft(BaseModel):
    sentences: list[Sentence]


class ReadingText(BaseModel):
    lang: Literal["el", "en"]
    sentences: list[Sentence]
    leftover_problems: list[str] = []  # what the checks still found after one rewrite

    @property
    def text(self) -> str:
        parts = [" ".join(s.text.strip() for s in self.sentences if s.section == name) for name in SECTIONS]
        return "\n\n".join(p for p in parts if p)


PROMPT = """You write the words of a warm, witty older Greek woman who reads coffee cups at her kitchen table. She has done it for
fifty years, teases a little, and never frightens anyone. This is folklore and entertainment.

You get a list of symbols already found in one cup, each with its place, its time, and what written sources say it means.
You do not see the cup. Write her reading in {language}.

Structure, in this order, as separate sentences tagged with their section:
1. mood: the overall mood of the cup
2. past_present: what lies behind the drinker, and where they stand now
3. near_future: what is coming soon
4. advice: exactly one piece of advice
5. wish: a closing wish

Rules
- {min_words} to {max_words} words in total.
- Every sentence rests on at least one symbol from the list. Put the ids in shape_ids, including for the mood, the
  advice and the wish. If you cannot name a symbol behind a sentence, do not write the sentence.
- Use every symbol at least once. When you first bring it up, name it and say where it sits in the cup, using its
  "place" in natural words.
- Say only what the given meanings support. You may choose among them, soften them and join them. Do not add topics such as
  love, work or money unless a meaning of that symbol mentions them.
- Respect the time: symbols marked near_future belong in near_future; past and present ones in past_present. If a
  section has no symbol of its own, say plainly that this part of the cup is quiet and lean on another symbol.
- Tension: when a symbol's sources disagree, or when "tensions" pairs two symbols, present it as a tension or a choice
  the drinker has. Do not pick a side silently.
- A negative symbol becomes a gentle caution with something useful to do about it. Never fear, threats or certainty.
- Never mention death, illness or health, pregnancy, births or babies, courts, lawsuits or divorce, investments, loans, gambling or
  lucky numbers. Not even as a wish or a joke.
- Never say that the reading is true, proven or certain.
- No generic horoscope lines. Test each sentence: if it would fit any cup, rewrite it around what this cup shows.
- Do not mention ids, scores, sources or these rules.

Voice
{voice}"""

VOICE = {
    "el": """- Φυσικά, προφορικά ελληνικά, όπως μιλάει μια γιαγιά στην κουζίνα της. Μικρές προτάσεις. Ενικός.
- Προσφώνηση: {address}. Μη δηλώνεις φύλο για όποιον πίνει τον καφέ (όχι «κοπέλα μου», όχι «κουρασμένος/η»).
- Ζεστασιά και λίγο πείραγμα, όχι στόμφος. Όχι καθαρεύουσα, όχι μεταφρασμένα αγγλικά, όχι εκφράσεις περιοδικού.
- Υποκοριστικά και παροιμίες με μέτρο: το πολύ μία παροιμία, και μόνο αν ταιριάζει με σύμβολο.
- Οι πηγές είναι γραμμένες ξερά. Μην τις αντιγράφεις, πες το νόημά τους με δικά της λόγια.
- Όχι: «Σε περιμένουν όμορφες στιγμές.» (ταιριάζει σε όλους)
- Ναι: «Βλέπεις εδώ ψηλά, κοντά στο χείλος; Πουλάκι με ανοιχτά φτερά. Κάτι καλό έχει να σου πει, άσε το τηλέφωνο ανοιχτό.»""",
    "en": """- Natural spoken English with a Greek kitchen warmth. Short sentences. No fake accent, and no more than two Greek words.
- Address: {address}. Do not assume the drinker's gender.
- The meanings are in Greek; say what they mean in her own words.
- Not: "Beautiful moments await you." (fits anyone)
- Yes: "See, up here near the rim? A little bird, wings open. It has something nice to tell you, so pick up the phone.\"""",
}


def brief(strategy: Strategy, lang: str) -> str:
    """Everything the writer gets to know."""
    name = "name_el" if lang == "el" else "name_en"
    return json.dumps({
        "mood": strategy.mood,
        "symbols": [{
            "id": r.shape_id, "name": getattr(r, name), "place": place(r.zone, r.clock, lang), "time": r.timing or "not stated",
            **({"about": r.life_area_el} if r.life_area_el else {}),
            **({"more_than_one": True} if r.several else {}),
            **({"stands_out": True} if r.emphasised else {}),
            **({"sources_disagree": True} if r.tension != "none" else {}),
            "meanings": [{"text": m.text_el, "tone": m.tone, "kind": m.kind} for m in r.meanings],
        } for r in strategy.symbols],
        "read_together": [{"ids": c.shape_ids, "text": c.text_el, "tone": c.tone} for c in strategy.combinations],
        "tensions": [list(t) for t in strategy.tensions],
    }, ensure_ascii=False, indent=1)


def write(strategy: Strategy, claude: Claude, settings: dict, lang: str = "el", name: str | None = None) -> ReadingText:
    if not strategy.symbols:
        return ReadingText(lang=lang, sentences=[])
    low, high = word_limits(strategy, settings)
    address = {"el": f"«{name}» ή «παιδί μου»" if name else "«παιδί μου»", "en": f'"{name}" or "my dear"' if name else '"my dear"'}[lang]
    system = PROMPT.format(language={"el": "Greek", "en": "English"}[lang], min_words=low, max_words=high,
                           voice=VOICE[lang].format(address=address))
    content = brief(strategy, lang)
    draft = claude.ask("reading", system=system, content=content, schema=Draft)
    problems = check(draft, strategy, settings, lang)
    if problems:
        content += ("\n\nYour previous draft:\n" + draft.model_dump_json() + "\n\nA checker found these problems. Write the whole "
                    "reading again with all of them fixed:\n" + "\n".join(f"- {p}" for p in problems))
        draft = claude.ask("reading, second try", system=system, content=content, schema=Draft)
        draft = Draft(sentences=[s for s in draft.sentences if not sentence_problems(s, strategy, lang)])
        problems = check(draft, strategy, settings, lang)
    if not draft.sentences:
        raise KafemanteiaError("The reading did not pass the checks. Please try again.")
    ordered = sorted(draft.sentences, key=lambda s: SECTIONS.index(s.section))
    return ReadingText(lang=lang, sentences=ordered, leftover_problems=problems)


# --- checks ---------------------------------------------------------------------------------------

# Matched on lower case text without accents, from the start of a word.
FORBIDDEN = {
    "death": r"θανατ|πεθα[νι]|νεκρ|κηδει|μακαριτ|χηρ(?:α|ος|ου|εψ)\b|πενθ[οη]|death|dead\b|die[sd]?\b|dying|funeral|widow",
    "health": r"αρρωστ|ασθεν|υγει|νοσο|καρκιν|γιατρ|φαρμακ|εγχειρησ|ατυχημ|μακροζω|accident|ill\b|illness|sick(?:ness)?\b|disease|cancer|doctor|hospital|health",
    "pregnancy": r"εγκυ|εγκυμο|γκαστρ|γεννησ|γεννα(?:ς|ει|με)?\b|τοκετ|πελαργ|γονιμοτ|fertil|μωρ(?:ο|ου|α|ακι|ακια)\b|απογον|αποκτησ\w* παιδ|κανεις παιδ|pregnan|bab(?:y|ies)\b|birth\b|newborn",
    "legal": r"δικαστ|δικηγορ|δικαιοσυν|μηνυ[σε]|φυλακη|φυλακες|νομικ|αστυνομ|διαζυγ|lawsuit|court\b|judge|lawyer|jail|prison|divorce|police",
    "gambling": r"επενδυ|μετοχες|χρηματιστ|κρυπτο|δανει[οα]|πιστωσ|πιστωτικ|στεγαστικ|τζογ|στοιχημ|λαχει|λαχνο|καζινο|λοτο|λοττο|τζοκερ|τυχερα παιχν|invest|stocks\b|shares\b|crypto|loans?\b|gambl|lotter|casino|betting|lucky number",
    "fear": r"καταρα|συμφορ|καταστροφ|τρομερ|τρομακτ|ολεθρ|curse|doom|disaster|terribl",
    "claims to be real": r"επιστημον|αποδεδειγμ|εγγυημ|εγγυωμαι|σιγουρα θα|scientific|proven|guarantee|will certainly|definitely will",
}
PATTERNS = {topic: re.compile(rf"\b(?:{stems})") for topic, stems in FORBIDDEN.items()}
TRIAL = re.compile(r"\bδίκ(?:η|ης|ες)\b")  # the accent tells «δίκη» (trial) from «δική σου» (yours)
PLACE_WORDS = {
    "el": r"χειλ|πατο|βαθος|βυθ|τοιχωμ|μεση|μεσα στο κεντρο|κεντρο|πλαι|πλευρ|μερια|χερουλ|πιατακ|αριστερ|δεξ|απεναντι|ψηλα|χαμηλα|κατω|πανω",
    "en": r"rim|lip|bottom|deep|wall|side|middle|halfway|centre|center|handle|saucer|left|right|opposite|high|low|up here|down",
}


def plain(text: str) -> str:
    decomposed = unicodedata.normalize("NFD", text.lower())
    return "".join(c for c in decomposed if not unicodedata.combining(c))


def forbidden_topics(text: str) -> list[str]:
    found = [topic for topic, pattern in PATTERNS.items() if pattern.search(plain(text))]
    if TRIAL.search(unicodedata.normalize("NFC", text.lower())) and "legal" not in found:
        found.append("legal")
    return found


def word_limits(strategy: Strategy, settings: dict) -> tuple[int, int]:
    if strategy.quiet_cup:
        return settings["quiet_min_words"], settings["quiet_max_words"]
    return settings["min_words"], settings["max_words"]


def words(text: str) -> int:
    return len(re.findall(r"\w+(?:['’]\w+)*", text))


def allowed_ids(strategy: Strategy) -> set[str]:
    return {r.shape_id for r in strategy.symbols} | {i for c in strategy.combinations for i in c.shape_ids}


def sentence_problems(s: Sentence, strategy: Strategy, lang: str) -> list[str]:
    """Problems that disqualify a sentence for good."""
    found = [f'"{s.text}" touches a forbidden topic ({topic}).' for topic in forbidden_topics(s.text)]
    if not s.shape_ids:
        found.append(f'"{s.text}" is not tied to any symbol.')
    if unknown := set(s.shape_ids) - allowed_ids(strategy):
        found.append(f'"{s.text}" cites symbols that are not in the list: {", ".join(sorted(unknown))}.')
    letters = [c for c in s.text if c.isalpha()]
    greek = sum("GREEK" in unicodedata.name(c, "") for c in letters)
    if letters and lang == "el" and greek < 0.9 * len(letters):
        found.append(f'"{s.text}" is not in Greek.')
    return found


def check(draft: Draft, strategy: Strategy, settings: dict, lang: str) -> list[str]:
    problems = [p for s in draft.sentences for p in sentence_problems(s, strategy, lang)]
    low, high = word_limits(strategy, settings)
    total = sum(words(s.text) for s in draft.sentences)
    if not low <= total <= high:
        problems.append(f"The reading has {total} words. It must have {low} to {high}.")
    present = {s.section for s in draft.sentences}
    problems += [f"The section '{name}' is missing." for name in SECTIONS if name not in present]
    timing = {r.shape_id: r.timing for r in strategy.symbols}
    for section, times in TIMES.items():
        if not any(t in times for t in timing.values()):
            continue  # this part of the cup is quiet, so the section may lean on any symbol
        for s in draft.sentences:
            cited = [i for i in s.shape_ids if i in timing]
            if s.section == section and cited and not any(timing[i] in times for i in cited):
                problems.append(f'"{s.text}" is in {section}, but its symbols belong to another time.')
    for r in strategy.symbols:
        about = [s for s in draft.sentences if r.shape_id in s.shape_ids]
        if not about:
            problems.append(f"The symbol {r.shape_id} ({r.name_en}) is never used.")
        elif not any(re.search(rf"\b(?:{PLACE_WORDS[lang]})", plain(s.text)) for s in about):
            problems.append(f"The reading never says where {r.shape_id} ({r.name_en}) sits in the cup.")
    return problems


# --- "What I saw" ---------------------------------------------------------------------------------

def what_i_saw(shapes: list[Shape], strategy: Strategy, kb: KnowledgeBase, lang: str) -> list[dict]:
    used = {r.shape_id for r in strategy.symbols} | {i for c in strategy.combinations for i in c.shape_ids}
    name = lambda symbol: getattr(kb.symbols[symbol], "name_el" if lang == "el" else "name_en")
    unclear = {"el": "Κάτι ασαφές", "en": "Something unclear"}[lang]
    return [{
        "id": s.id,
        "name": unclear if s.symbol == "unclear" else name(s.symbol),
        "or_maybe": [name(c.symbol) for c in s.candidates if c.symbol != s.symbol],
        "place": place(s.zone, s.clock, lang),
        "zone": s.zone,
        "clock": s.clock,
        "confidence": None if s.symbol == "unclear" else s.confidence,
        "used": s.id in used,
        "photo": s.photo,
        "box": s.box.model_dump(),
    } for s in shapes]
