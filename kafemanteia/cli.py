"""Command line.

    kafemanteia check  [FOLDER]    are these photos good enough?
"""

import argparse
import sys
from pathlib import Path

from . import load_config, photos
from .claude import Claude, KafemanteiaError
from .photos import VIEWS

TEXT = {
    "ask_view": {"el": "{n}. {view}\n   Αρχείο (κενό για παράλειψη): ", "en": "{n}. {view}\n   File (empty to skip): "},
    "ask_which": {"el": "Τι δείχνει το {name}; [{views}, κενό = αγνόησέ το]: ", "en": "What does {name} show? [{views}, empty = ignore]: "},
    "intro": {"el": "Θέλω 4 έως 6 φωτογραφίες. Κράτα το φλιτζάνι ακίνητο, με το χερούλι προς το μέρος σου.", "en": "I need 4 to 6 photos. Keep the cup still, with the handle towards you."},
    "above": {"el": "Λείπει η φωτογραφία από ψηλά. Χωρίς αυτή δεν βρίσκω θέσεις μέσα στο φλιτζάνι.", "en": "The photo from above is missing. Without it I cannot place anything in the cup."},
    "count": {"el": "Χρειάζομαι τουλάχιστον 4 φωτογραφίες. Λείπουν: {missing}", "en": "I need at least 4 photos. Missing: {missing}"},
    "good": {"el": "καλή", "en": "good"},
    "retake": {"el": "ξανά", "en": "retake"},
    "no_framing": {"el": "Το κάδρο δεν ελέγχθηκε.", "en": "Framing was not checked."},
}


def say(key: str, lang: str, **values) -> str:
    return TEXT[key][lang].format(**values)


def gather(folder: Path | None, lang: str) -> dict[str, Path]:
    """Photos by view: from file names, and by asking for whatever the names do not tell."""
    if folder is None:
        print(say("intro", lang))
        answers = {v: input(say("ask_view", lang, n=n, view=VIEWS[v][lang])).strip(" '\"") for n, v in enumerate(VIEWS, 1)}
        return {view: Path(answer).expanduser() for view, answer in answers.items() if answer}
    if not folder.is_dir():
        raise KafemanteiaError(f"No such folder: {folder}")
    found, other = photos.find_photos(folder)
    for path in other if sys.stdin.isatty() else []:
        free = [v for v in VIEWS if v not in found]
        answer = input(say("ask_which", lang, name=path.name, views=", ".join(free))).strip().lower()
        if answer in free:
            found[answer] = path
    return found


def intake(paths: dict[str, Path], config: dict, claude: Claude | None, lang: str) -> list[photos.Photo] | None:
    """Load and check the photos, print a verdict for each. None if something must be retaken."""
    loaded = [photos.load(view, paths[view], config["photos"]) for view in VIEWS if view in paths]
    if claude and all(not p.problems for p in loaded):
        photos.check_framing(loaded, claude)
    for photo in loaded:
        print(f"  {photo.view:9} {say('retake' if photo.problems else 'good', lang)}")
        for line in photos.advice(photo, lang):
            print(f"            {line}")
    gap = photos.missing_views(paths)
    if gap:
        print(say(gap, lang, missing=", ".join(VIEWS[v][lang] for v in VIEWS if v not in paths)))
    return None if gap or any(p.problems for p in loaded) else loaded


def check(args, config) -> int:
    claude = None if args.no_framing else Claude(config)
    ok = intake(gather(args.folder, args.lang), config, claude, args.lang)
    if args.no_framing:
        print(say("no_framing", args.lang))
    return 0 if ok else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="kafemanteia", description="Reads Greek coffee cups. For entertainment only.")
    commands = parser.add_subparsers(required=True)
    p = commands.add_parser("check", help="check photos of a cup")
    p.add_argument("folder", type=Path, nargs="?")
    p.add_argument("--no-framing", action="store_true", help="only the checks that need no API key")
    p.set_defaults(run=check)
    for p in commands.choices.values():
        p.add_argument("--lang", choices=["el", "en"], default="el")
    args = parser.parse_args(argv)
    try:
        return args.run(args, load_config())
    except KafemanteiaError as error:
        print(error, file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    sys.exit(main())
