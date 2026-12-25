"""One cup from start to finish: see, interpret, tell. Shared by the command line, the web page and the evaluation."""

from collections.abc import Callable

from pydantic import BaseModel

from .claude import Claude
from .detect import Detection, detect
from .knowledge import KnowledgeBase
from .photos import Photo
from .reading import ReadingText, what_i_saw, write
from .strategy import Strategy, interpret


class Result(BaseModel):
    detection: Detection
    strategy: Strategy
    reading: ReadingText
    usd: float


def see(photos: list[Photo], kb: KnowledgeBase, claude: Claude, config: dict) -> Detection:
    return detect(photos, kb.vision_vocabulary(), claude, config["detection"])


def tell(detection: Detection, kb: KnowledgeBase, claude: Claude, config: dict, lang: str = "el", name: str | None = None) -> Result:
    strategy = interpret(detection, kb, config)
    reading = write(strategy, claude, config["reading"], lang, name)
    return Result(detection=detection, strategy=strategy, reading=reading, usd=claude.usd)


def read_cup(photos: list[Photo], kb: KnowledgeBase, claude: Claude, config: dict, lang: str = "el", name: str | None = None,
             progress: Callable[[str], None] = lambda stage: None) -> Result:
    progress("looking")
    detection = see(photos, kb, claude, config)
    progress("writing")
    return tell(detection, kb, claude, config, lang, name)


def seen_list(result: Result, kb: KnowledgeBase) -> list[dict]:
    return what_i_saw(result.detection.shapes, result.strategy, kb, result.reading.lang)
