"""Evaluation: labels, the locked test set, metrics, and learning from corrections.

Rules this file enforces:
- a cup is run only after its labels are finished, and its labels are frozen after the first run
- the test cups are drawn at random, once, before any run
- learning refuses the test cups, and their errors are never listed, only counted
"""

import json
import math
import random
import re
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

from pydantic import BaseModel

from . import ROOT, photos
from .claude import Claude, KafemanteiaError
from .cup import Result, read_cup
from .detect import Box, Clock, Shape, hours_apart, overlap
from .knowledge import LEARNED, KnowledgeBase, Zone

TARGET_CUPS, TEST_CUPS = 30, 10


class Label(BaseModel):
    symbol: str  # a symbol id, "unclear", or "other" (a clear shape that is not in our list)
    note: str = ""  # what it looks like, in the owner's words
    photo: photos.View
    box: Box
    zone: Zone
    clock: Clock | None


class CupLabels(BaseModel):
    finished: bool = False
    shapes: list[Label] = []


class Verdict(BaseModel):
    number: int
    support: Literal["supported", "partly", "unsupported"]


class Verdicts(BaseModel):
    verdicts: list[Verdict]


class CupResult(BaseModel):
    cup: str
    result: Result
    verdicts: list[Verdict]


class Store:
    """Files under eval/. Photos stay on this computer: git ignores them."""

    def __init__(self, folder: Path = ROOT / "eval"):
        self.folder = folder

    def cups(self) -> list[str]:
        root = self.folder / "photos"
        return sorted(p.name for p in root.iterdir() if p.is_dir()) if root.is_dir() else []

    def cup_folder(self, cup: str) -> Path:
        if cup not in self.cups():
            raise KafemanteiaError(f"No such cup: {cup}")
        return self.folder / "photos" / cup

    def prepared(self, cup: str) -> dict[str, Path]:
        folder = self.cup_folder(cup) / "prepared"
        return {v: folder / f"{v}.jpg" for v in photos.VIEWS if (folder / f"{v}.jpg").is_file()}

    def labels(self, cup: str) -> CupLabels:
        path = self.folder / "labels" / f"{cup}.json"
        return CupLabels.model_validate_json(path.read_text(encoding="utf-8")) if path.is_file() else CupLabels()

    def save_labels(self, cup: str, labels: CupLabels) -> None:
        self.cup_folder(cup)
        if self.was_run(cup):
            raise KafemanteiaError(f"The app has already read {cup}, so its labels are frozen.")
        write_json(self.folder / "labels" / f"{cup}.json", labels.model_dump())

    def was_run(self, cup: str) -> bool:
        return any((self.folder / "results").glob(f"*/{cup}.json"))

    def test_cups(self) -> set[str]:
        path = self.folder / "split.json"
        if not path.is_file():
            raise KafemanteiaError("Draw the test cups first: kafemanteia eval split")
        return set(json.loads(path.read_text())["test"])

    def draw_split(self, few: bool = False) -> list[str]:
        path, cups = self.folder / "split.json", self.cups()
        if path.is_file():
            raise KafemanteiaError("The test cups are already drawn and locked.")
        if len(cups) < TARGET_CUPS and not few:
            raise KafemanteiaError(f"{len(cups)} cups so far, the target is {TARGET_CUPS}. To draw a third of them now, add --few.")
        if len(cups) < 3:
            raise KafemanteiaError("At least 3 cups are needed.")
        size = TEST_CUPS if len(cups) >= TARGET_CUPS else len(cups) // 3
        test = sorted(random.SystemRandom().sample(cups, size))
        write_json(path, {"test": test, "drawn_from": cups, "drawn_at": now()})
        return test


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H-%M-%S")


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


# --- running --------------------------------------------------------------------------------------

JUDGE_PROMPT = """You check whether each sentence of a coffee cup reading is supported by the notes it cites. The notes give, for each
symbol, its place, its time and what written sources say it means.

- supported: the claim follows from the cited symbols' meanings, place or time. Paraphrase, warmth, small talk and a softened tone
  are fine.
- partly: some of it follows, but it adds a concrete claim the notes do not contain (a person, topic, event or time).
- unsupported: the main claim is not in the cited notes, or the sentence would fit any cup.
Judge every sentence by its number. Do not judge style."""


def judge(result: Result, claude: Claude) -> list[Verdict]:
    from .reading import brief
    sentences = result.reading.sentences
    if not sentences:
        return []
    numbered = "\n".join(f"{n}. [{', '.join(s.shape_ids)}] {s.text}" for n, s in enumerate(sentences, 1))
    answer = claude.ask("judge", system=JUDGE_PROMPT, schema=Verdicts,
                        content=f"Notes:\n{brief(result.strategy, result.reading.lang)}\n\nSentences:\n{numbered}")
    by_number = {v.number: v for v in answer.verdicts}
    return [by_number[n] for n in range(1, len(sentences) + 1) if n in by_number]


def choose_cups(store: Store, which: Literal["dev", "test"]) -> list[str]:
    test = store.test_cups()
    cups = [c for c in store.cups() if (c in test) == (which == "test")]
    waiting = [c for c in cups if not store.labels(c).finished]
    if waiting:
        raise KafemanteiaError(f"Finish the labels first, before seeing the app's answers: {', '.join(waiting)}")
    if not cups:
        raise KafemanteiaError(f"There are no {which} cups.")
    return cups


def run(store: Store, which: Literal["dev", "test"], config: dict, max_usd: float, make_claude=Claude, say=print) -> Path:
    cups, kb = choose_cups(store, which), KnowledgeBase()
    folder, spent = store.folder / "results" / f"{now()}-{which}", 0.0
    if which == "test":
        log = store.folder / "test_runs.json"
        runs = json.loads(log.read_text()) if log.is_file() else []
        write_json(log, runs + [{"at": now(), "folder": folder.name}])
        say(f"This is look number {len(runs) + 1} at the test cups. Every look makes them a little less of a fair test.")
    for cup in cups:
        if spent >= max_usd:
            say(f"Stopped before {cup}: ${spent:.2f} spent, the limit is ${max_usd:.2f}.")
            break
        claude = make_claude(config)
        loaded = [photos.load(v, p, config["photos"]) for v, p in store.prepared(cup).items()]
        if photos.missing_views([p.view for p in loaded]):
            raise KafemanteiaError(f"{cup} has too few prepared photos. Run: kafemanteia eval prepare")
        result = read_cup(loaded, kb, claude, config)
        write_json(folder / f"{cup}.json", CupResult(cup=cup, result=result, verdicts=judge(result, claude)).model_dump())
        spent += claude.usd
        say(f"{cup}: done, ${claude.usd:.2f}")
    return folder


# --- metrics --------------------------------------------------------------------------------------

class Share(BaseModel):
    hits: int = 0
    total: int = 0

    def __add__(self, other):
        return Share(hits=self.hits + other.hits, total=self.total + other.total)

    def __str__(self):
        if not self.total:
            return "no cases"
        low, high = wilson(self.hits, self.total)
        return f"{self.hits}/{self.total} = {self.hits / self.total:.0%} (likely range {low:.0%} to {high:.0%})"


def wilson(hits: int, total: int, z: float = 1.96) -> tuple[float, float]:
    """95% interval. Rough: shapes in one cup are not independent of each other."""
    p, d = hits / total, 1 + z * z / total
    middle = (p + z * z / (2 * total)) / d
    half = z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / d
    return max(0.0, middle - half), min(1.0, middle + half)


def match(labels: list[Label], shapes: list[Shape], settings: dict) -> dict[int, int]:
    """Label number -> shape number, one to one, best overlap first. Names count only across two different photos."""
    def score(label, shape):
        if label.photo == shape.photo:
            same = overlap(label.box, shape.box)
            return same if same >= settings["min_overlap"] else 0.0
        close = label.zone == shape.zone and hours_apart(label.clock, shape.clock) <= settings["clock_tolerance"]
        return 0.01 if close and label.symbol in [c.symbol for c in shape.candidates] else 0.0

    pairs = sorted(((score(a, b), i, j) for i, a in enumerate(labels) for j, b in enumerate(shapes)), reverse=True)
    matched = {}
    for s, i, j in pairs:
        if s > 0 and i not in matched and j not in matched.values():
            matched[i] = j
    return matched


def measure(labels: CupLabels, cup: CupResult, settings: dict) -> dict[str, Share]:
    shapes, named = cup.result.detection.shapes, lambda x: x.symbol not in ("unclear", "other")
    pairs = [(labels.shapes[i], shapes[j]) for i, j in match(labels.shapes, shapes, settings).items()]
    top1 = sum(named(a) and a.symbol == b.symbol for a, b in pairs)
    top3 = sum(named(a) and a.symbol in [c.symbol for c in b.candidates] for a, b in pairs)
    guesses = sum(bool(s.candidates) for s in shapes)
    detection, sentences, allowed = cup.result.detection, cup.result.reading.sentences, {s.id for s in shapes}
    return {
        "precision, place only": Share(hits=len(pairs), total=len(shapes)),
        "precision, first choice": Share(hits=top1, total=sum(map(named, shapes))),
        "precision, any of 3": Share(hits=top3, total=guesses),
        "recall, place only": Share(hits=len(pairs), total=len(labels.shapes)),
        "recall, first choice": Share(hits=top1, total=sum(map(named, labels.shapes))),
        "recall, any of 3": Share(hits=top3, total=sum(map(named, labels.shapes))),
        "zone right, when found": Share(hits=sum(a.zone == b.zone for a, b in pairs), total=len(pairs)),
        "clock within 1 hour, when found": Share(hits=sum(hours_apart(a.clock, b.clock) <= 1 for a, b in pairs), total=len(pairs)),
        "shapes seen by 2+ runs": Share(hits=len(shapes), total=len(shapes) + detection.single_run_shapes),
        "shapes seen by every run": Share(hits=sum(s.runs_found == detection.runs for s in shapes), total=len(shapes) + detection.single_run_shapes),
        "sentences citing a real symbol": Share(hits=sum(bool(s.shape_ids) and set(s.shape_ids) <= allowed for s in sentences), total=len(sentences)),
        "sentences supported (judge)": Share(hits=sum(v.support == "supported" for v in cup.verdicts), total=len(sentences)),
    }


def load_results(folder: Path) -> list[CupResult]:
    cups = [CupResult.model_validate_json(p.read_text(encoding="utf-8")) for p in sorted(folder.glob("*.json"))]
    if not cups:
        raise KafemanteiaError(f"No results in {folder}")
    return cups


def report(store: Store, folder: Path, config: dict) -> str:
    cups, test = load_results(folder), store.test_cups()
    fair = [c for c in cups if not c.result.detection.served_by_fallback]
    totals: dict[str, Share] = defaultdict(Share)
    for c in fair:
        for name, share in measure(store.labels(c.cup), c, config["detection"]).items():
            totals[name] += share
    lines = [f"{folder.name}: {len(fair)} cups" + (f" ({len(cups) - len(fair)} left out: a backup model answered)" if len(fair) < len(cups) else "")]
    lines += [f"  {name:34} {share}" for name, share in totals.items()]
    lines += ["", "'Citing a real symbol' is close to 100% by design: other sentences are dropped. 'Supported' is a model's opinion; spot-check it."]
    if any(c.cup in test for c in cups):
        return "\n".join(lines + ["Test cups: errors are not listed, so that nobody tunes on them."])
    confused, missed = mistakes(store, fair, config["detection"])
    lines += ["", "Most common mistakes (label -> app):"] + [f"  {n} x  {a} -> {b}" for (a, b), n in confused.most_common(10)]
    lines += ["Most often missed:"] + [f"  {n} x  {a}" for a, n in missed.most_common(10)]
    weak = [(c.cup, c.result.reading.sentences[v.number - 1].text) for c in fair for v in c.verdicts if v.support != "supported"]
    return "\n".join(lines + ["Sentences the judge did not fully accept:"] + [f"  {cup}: {text}" for cup, text in weak[:15]])


# --- learning from corrections --------------------------------------------------------------------

def mistakes(store: Store, cups: list[CupResult], settings: dict) -> tuple[Counter, Counter]:
    test = store.test_cups()
    if any(c.cup in test for c in cups):
        raise KafemanteiaError("Test cups must never be used for tuning.")
    confused, missed = Counter(), Counter()
    for c in cups:
        labels, shapes = store.labels(c.cup).shapes, c.result.detection.shapes
        matched = match(labels, shapes, settings)
        for i, label in enumerate(labels):
            if label.symbol in ("unclear", "other"):
                continue
            if i not in matched:
                missed[label.symbol] += 1
            elif shapes[matched[i]].symbol != label.symbol:
                confused[label.symbol, shapes[matched[i]].symbol] += 1
    return confused, missed


def learn(store: Store, folder: Path, config: dict, path: Path = LEARNED, least: int = 2, most_examples: int = 3) -> dict:
    """Write lookalikes and examples from the development cups to data/learned.json, which the vision step reads.

    Lookalikes: pairs confused at least `least` times. Examples: the owner's own notes on how a shape looked.
    """
    from .reading import forbidden_topics
    confused, _ = mistakes(store, load_results(folder), config["detection"])
    known, test = KnowledgeBase().symbols, store.test_cups()
    learned = defaultdict(lambda: {"lookalikes": [], "examples": []})
    for (label, app), n in confused.most_common():
        if n >= least and app in known:
            learned[label]["lookalikes"].append(app)
            learned[app]["lookalikes"].append(label)
    for cup in (c for c in store.cups() if c not in test):
        for label in store.labels(cup).shapes:
            note = re.sub(r"\s+", " ", label.note).strip()[:120]
            examples = learned[label.symbol]["examples"] if label.symbol in known and note else None
            if examples is not None and len(examples) < most_examples and note not in examples and not forbidden_topics(note):
                examples.append(note)
    data = {k: v for k, v in sorted(learned.items()) if v["lookalikes"] or v["examples"]}
    write_json(path, data)
    return data
