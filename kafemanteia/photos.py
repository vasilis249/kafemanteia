"""Photo intake: checks, contrast copy, resizing.

Photos stay in memory. The app writes no copy to disk unless the user asks to keep them.
"""

import io
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, get_args

import cv2
import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError
from pillow_heif import register_heif_opener
from pydantic import BaseModel

from .claude import Claude, KafemanteiaError, image_block

register_heif_opener()

View = Literal["above", "handle", "opposite", "left", "right", "saucer"]
VIEWS: dict[str, dict[str, str]] = {
    "above": {"el": "από ψηλά, με το χερούλι προς το μέρος σου", "en": "from above, handle towards you"},
    "handle": {"el": "το εσωτερικό τοίχωμα πίσω από το χερούλι", "en": "the inner wall behind the handle"},
    "opposite": {"el": "το εσωτερικό τοίχωμα απέναντι από το χερούλι", "en": "the inner wall opposite the handle"},
    "left": {"el": "το αριστερό εσωτερικό τοίχωμα", "en": "the left inner wall"},
    "right": {"el": "το δεξί εσωτερικό τοίχωμα", "en": "the right inner wall"},
    "saucer": {"el": "το πιατάκι", "en": "the saucer"},
}
assert set(VIEWS) == set(get_args(View))
EXTENSIONS = {".jpg", ".jpeg", ".png", ".heic", ".heif", ".webp"}
MIN_PHOTOS = 4

RETAKE = {
    "unreadable": {"el": "Το αρχείο δεν ανοίγει ως φωτογραφία. Διάλεξε άλλο.", "en": "This file does not open as a photo. Choose another."},
    "too_small": {"el": "Η φωτογραφία είναι πολύ μικρή. Στείλε την αρχική, όχι στιγμιότυπο ή συμπιεσμένη.", "en": "The photo is too small. Use the original, not a screenshot or a compressed copy."},
    "too_dark": {"el": "Είναι σκοτεινή. Πήγαινε δίπλα σε παράθυρο, στο φως της ημέρας, χωρίς φλας.", "en": "Too dark. Move next to a window, in daylight, without flash."},
    "too_bright": {"el": "Γυαλίζει ή «καίγεται» από το φως. Κλείσε το φλας και απομακρύνσου από τον ήλιο.", "en": "Glare or overexposed. Turn the flash off and move out of direct sun."},
    "blurry": {"el": "Είναι θολή. Κράτα σταθερά το κινητό, άγγιξε το κατακάθι στην οθόνη για εστίαση και ξαναβγάλ' την.", "en": "Blurry. Hold the phone still, tap the grounds on the screen to focus, and retake."},
    "cut_off": {"el": "Κόβεται ένα κομμάτι. Απομακρύνσου λίγο, να χωράει ολόκληρο.", "en": "Part of it is cut off. Step back a little so that all of it fits."},
    "too_far": {"el": "Είσαι μακριά. Πλησίασε, ώστε το φλιτζάνι να γεμίζει σχεδόν όλη την εικόνα.", "en": "Too far away. Move closer so that the cup almost fills the picture."},
    "wrong_view": {"el": "Δεν δείχνει τη σωστή πλευρά. Χρειάζομαι: {view}.", "en": "This is not the requested view. Needed: {view}."},
    "not_a_cup": {"el": "Δεν βλέπω φλιτζάνι με κατακάθι ή πιατάκι.", "en": "I cannot see a cup with grounds, or a saucer."},
}


@dataclass
class Photo:
    view: str
    image: Image.Image  # upright, no metadata, already at the size the model sees
    measurements: dict[str, float]
    problems: list[str]

    @property
    def jpeg(self) -> bytes:
        return to_jpeg(self.image)

    @property
    def contrast_jpeg(self) -> bytes:
        return to_jpeg(contrast_copy(self.image))


def load(view: str, source: Path | bytes, limits: dict) -> Photo:
    try:
        with Image.open(io.BytesIO(source) if isinstance(source, bytes) else source) as raw:
            image = ImageOps.exif_transpose(raw).convert("RGB")
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
        return Photo(view, Image.new("RGB", (28, 28)), {}, ["unreadable"])
    measured = measure(image)
    # A new image carries over pixels only, so location and other metadata are gone.
    small = fit(image, limits)
    clean = Image.new("RGB", small.size)
    clean.paste(small)
    return Photo(view, clean, measured, judge(measured, limits))


def fit(image: Image.Image, limits: dict) -> Image.Image:
    size = resized_size(*image.size, limits["max_edge_px"], limits["max_visual_tokens"])
    return image if size == image.size else image.resize(size, Image.Resampling.LANCZOS)


def measure(image: Image.Image) -> dict[str, float]:
    scale = 1000 / max(image.size)
    small = np.asarray(image.resize([max(1, round(x * scale)) for x in image.size], Image.Resampling.LANCZOS))
    gray = cv2.cvtColor(small, cv2.COLOR_RGB2GRAY)
    h, w = gray.shape
    middle = gray[int(h * 0.15): max(int(h * 0.85), 1), int(w * 0.15): max(int(w * 0.85), 1)]
    edges = cv2.Laplacian(middle, cv2.CV_64F)
    tiles = [t.var() for row in np.array_split(edges, 6) for t in np.array_split(row, 6, axis=1) if t.size]
    return {
        "short_side_px": min(image.size),
        "light": float(np.percentile(gray, 90)),  # how bright the brightest tenth is (white china)
        "burnt_out": float((small.min(axis=2) >= 252).mean()),  # share of pure white pixels
        "sharpness": float(np.percentile(tiles, 85)),  # sharpest parts of the middle; a soft background is fine
    }


def judge(m: dict[str, float], limits: dict) -> list[str]:
    problems = []
    if m["short_side_px"] < limits["min_short_side_px"]:
        problems.append("too_small")
    if m["light"] < limits["min_light"]:
        problems.append("too_dark")
    if m["burnt_out"] > limits["max_burnt_out"]:
        problems.append("too_bright")
    if m["sharpness"] < limits["min_sharpness"] and "too_dark" not in problems:
        problems.append("blurry")  # darkness lowers sharpness too, so report only the cause
    return problems


def contrast_copy(image: Image.Image) -> Image.Image:
    """Local contrast on lightness only, so colours stay true. Same size, so positions match the original."""
    lab = cv2.cvtColor(np.asarray(image), cv2.COLOR_RGB2LAB)
    lab[..., 0] = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8, 8)).apply(lab[..., 0])
    return Image.fromarray(cv2.cvtColor(lab, cv2.COLOR_LAB2RGB))


def to_jpeg(image: Image.Image, quality: int = 88) -> bytes:
    out = io.BytesIO()
    image.save(out, "JPEG", quality=quality)
    return out.getvalue()


def resized_size(width: int, height: int, max_edge: int, max_tokens: int) -> tuple[int, int]:
    """The size the API would shrink an image to. Sending that size keeps returned pixel boxes exact."""
    def fits(w, h):
        across, down = math.ceil(w / 28), math.ceil(h / 28)
        return max(across, down) * 28 <= max_edge and across * down <= max_tokens

    if fits(width, height):
        return width, height
    if height > width:
        h, w = resized_size(height, width, max_edge, max_tokens)
        return w, h
    aspect, low, high = width / height, 1, width
    while low + 1 < high:
        mid = (low + high) // 2
        if fits(mid, max(round(mid / aspect), 1)):
            low = mid
        else:
            high = mid
    return low, max(round(low / aspect), 1)


def rotate_handle_to_six(image: Image.Image, handle_clock: int) -> Image.Image:
    return image.rotate((handle_clock - 6) * 30, expand=True, resample=Image.Resampling.BICUBIC, fillcolor=(128, 128, 128))


# --- framing: what code cannot judge well ---------------------------------------------------------

class Framing(BaseModel):
    view: View
    shows: Literal["whole_cup_from_above", "inner_wall", "saucer", "something_else"]
    problem: Literal["none", "cut_off", "too_far"]
    handle_clock: Literal[1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12] | None


class FramingReport(BaseModel):
    photos: list[Framing]


FRAMING_PROMPT = """You check whether photos of a Greek coffee cup are framed well enough to be examined later.
Look at framing only. Do not describe or interpret the coffee grounds.

For each photo, in the order given, report:
- shows: what the photo actually shows.
- problem: cut_off if part of the requested subject is outside the picture. The subject is the whole rim for
  "above", the whole saucer for "saucer", and the wall from rim to bottom for the side views. too_far if the cup
  or saucer fills less than about a third of the picture. Otherwise none.
- handle_clock: only for "above", the clock direction of the handle as it appears in the picture (12 = top of
  the picture, 3 = right). null for every other view, or if the handle is not visible."""


def check_framing(photos: list[Photo], claude: Claude, limits: dict) -> None:
    """Adds framing problems to the photos, and turns the view from above so that the handle is at 6."""
    content = []
    for photo in photos:
        small = photo.image.copy()
        small.thumbnail((900, 900))
        content += [{"type": "text", "text": f"Requested view: {photo.view}"}, image_block(to_jpeg(small))]
    report = claude.ask("framing", system=FRAMING_PROMPT, content=content, schema=FramingReport, effort="low")
    by_view = {f.view: f for f in report.photos}
    for photo in photos:
        framing = by_view.get(photo.view)
        if framing is None:
            raise KafemanteiaError(f"The framing check skipped the photo '{photo.view}'. Please try again.")
        wanted = {"above": "whole_cup_from_above", "saucer": "saucer"}.get(photo.view, "inner_wall")
        if framing.shows == "something_else":
            photo.problems.append("not_a_cup")
        elif framing.shows != wanted:
            photo.problems.append("wrong_view")
        elif framing.problem != "none":
            photo.problems.append(framing.problem)
        if photo.view == "above" and framing.handle_clock and 2 <= abs(framing.handle_clock - 6):
            photo.image = fit(rotate_handle_to_six(photo.image, framing.handle_clock), limits)


# --- the set as a whole ---------------------------------------------------------------------------

def find_photos(folder: Path) -> tuple[dict[str, Path], list[Path]]:
    """Photos named after a view (above.jpg, left_2.heic ...), and image files that match no view."""
    found, other = {}, []
    for path in sorted(folder.iterdir()):
        if path.suffix.lower() not in EXTENSIONS:
            continue
        view = next((v for v in VIEWS if path.stem.lower().startswith(v)), None)
        if view and view not in found:
            found[view] = path
        else:
            other.append(path)
    return found, other


def missing_views(views) -> str | None:
    if "above" not in views:
        return "above"
    return "count" if len(views) < MIN_PHOTOS else None


def advice(photo: Photo, lang: str) -> list[str]:
    return [RETAKE[p][lang].format(view=VIEWS[photo.view][lang]) for p in photo.problems]


def keep(photos: list[Photo], folder: Path) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    for photo in photos:
        (folder / f"{photo.view}.jpg").write_bytes(photo.jpeg)
