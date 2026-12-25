"""Command line.

    kafemanteia check  [FOLDER]    are these photos good enough?
    kafemanteia detect [FOLDER]    which shapes are in the cup? (JSON, no meanings)
    kafemanteia explain SHAPES     how the saved shapes would be scored and interpreted (no API key needed)
    kafemanteia read   [FOLDER]    the whole thing: photos in, reading out
    kafemanteia serve              the web page for phones on the home network
    kafemanteia eval ...           labels, test set, metrics (see: kafemanteia eval --help)
"""

import argparse
import os
import secrets
import sys
from collections import Counter
from pathlib import Path

from . import evaluate, load_config, photos
from .claude import Claude, KafemanteiaError
from .cup import Result, see, seen_list, tell
from .detect import Detection
from .knowledge import KnowledgeBase
from .photos import VIEWS
from .reading import NOTE, SILENT
from .strategy import Strategy, interpret

TEXT = {
    "ask_view": {"el": "{n}. {view}\n   Αρχείο (κενό για παράλειψη): ", "en": "{n}. {view}\n   File (empty to skip): "},
    "ask_which": {"el": "Τι δείχνει το {name}; [{views}, κενό = αγνόησέ το]: ", "en": "What does {name} show? [{views}, empty = ignore]: "},
    "intro": {"el": "Θέλω 4 έως 6 φωτογραφίες. Κράτα το φλιτζάνι ακίνητο, με το χερούλι προς το μέρος σου.", "en": "I need 4 to 6 photos. Keep the cup still, with the handle towards you."},
    "above": {"el": "Λείπει η φωτογραφία από ψηλά. Χωρίς αυτή δεν βρίσκω θέσεις μέσα στο φλιτζάνι.", "en": "The photo from above is missing. Without it I cannot place anything in the cup."},
    "count": {"el": "Χρειάζομαι τουλάχιστον 4 φωτογραφίες. Λείπουν: {missing}", "en": "I need at least 4 photos. Missing: {missing}"},
    "good": {"el": "καλή", "en": "good"},
    "retake": {"el": "ξανά", "en": "retake"},
    "looking": {"el": "Κοιτάζω το φλιτζάνι τρεις φορές. Παίρνει λίγα λεπτά.", "en": "Looking at the cup three times. This takes a few minutes."},
    "agreement": {"el": "Σχήματα: {all} και στις {runs} ματιές, {some} σε λιγότερες, {once} μόνο σε μία (δεν μετράνε).", "en": "Shapes: {all} in all {runs} runs, {some} in fewer, {once} in one run only (left out)."},
    "cost": {"el": "Κόστος περίπου ${usd:.2f} ({calls} κλήσεις).", "en": "Cost about ${usd:.2f} ({calls} calls)."},
    "fallback": {"el": "Σημείωση: κάποια απάντηση την έδωσε εφεδρικό μοντέλο.", "en": "Note: a backup model gave at least one of the answers."},
    "privacy": {
        "el": "Οι φωτογραφίες πάνε στο Claude API της Anthropic, που τις κρατά έως 30 ημέρες. Εμείς δεν αποθηκεύουμε αντίγραφο.",
        "en": "Photos go to Anthropic's Claude API, which keeps them for up to 30 days. We save no copy.",
    },
    "saw": {"el": "ΤΙ ΕΙΔΑ", "en": "WHAT I SAW"},
    "saw_help": {"el": "* = μπήκε στην ανάγνωση. Το ποσοστό λέει πόσο σίγουρα ξεχώρισα το σχήμα, όχι αν θα συμβεί κάτι.", "en": "* = used in the reading. The percentage is how clearly I made out the shape, not how likely anything is."},
    "or": {"el": "ή ίσως", "en": "or maybe"},
    "leftover": {"el": "Οι έλεγχοι βρήκαν ακόμη:", "en": "The checks still found:"},
    "trace": {"el": "ΑΠΟ ΠΟΥ ΒΓΑΙΝΕΙ ΚΑΘΕ ΠΡΟΤΑΣΗ", "en": "WHERE EACH SENTENCE COMES FROM"},
    "serve": {
        "el": "Άνοιξε στο κινητό (ίδιο Wi-Fi): {url}\nΚωδικός: {passcode}\nCtrl+C για τέλος.",
        "en": "Open on your phone (same Wi-Fi): {url}\nPasscode: {passcode}\nCtrl+C to stop.",
    },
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
        photos.check_framing(loaded, claude, config["photos"])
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


def seen(args, config, claude) -> Detection | None:
    """Photos in, merged shapes out. None if photos must be retaken."""
    loaded = intake(gather(args.folder, args.lang), config, claude, args.lang)
    if not loaded:
        return None
    if args.keep_photos:
        photos.keep(loaded, args.keep_photos)
    print(say("looking", args.lang), file=sys.stderr)
    return see(loaded, KnowledgeBase(), claude, config)


def cost(claude, lang) -> str:
    text = say("cost", lang, usd=claude.usd, calls=len(claude.calls))
    return text + (" " + say("fallback", lang) if claude.fallback_used else "")


def detect(args, config) -> int:
    claude = Claude(config)
    detection = seen(args, config, claude)
    if detection is None:
        return 1
    result = detection.model_dump_json(indent=2)
    if args.out:
        args.out.write_text(result, encoding="utf-8")
    else:
        print(result)
    found = Counter(s.runs_found for s in detection.shapes)
    print(say("agreement", args.lang, all=found[detection.runs], some=len(detection.shapes) - found[detection.runs],
              once=detection.single_run_shapes, runs=detection.runs), file=sys.stderr)
    print(cost(claude, args.lang), file=sys.stderr)
    return 0


def show_strategy(s: Strategy) -> None:
    print(f"{'shape':6}{'symbol':18}{'conf':>6}{'size':>6}{'zone':>6}{'score':>7}  outcome")
    for r in s.table:
        print(f"{r.shape_id:6}{r.symbol:18}{r.confidence:6.2f}{r.size_weight:6.1f}{r.zone_weight:6.1f}{r.score:7.3f}  {r.outcome}")
    print(f"\nmood: {s.mood}   zones: {s.convention}   quiet cup: {s.quiet_cup}")
    for r in s.symbols:
        extra = ", ".join(x for x in [r.life_area_el, "emphasised" if r.emphasised else "", "contradicts itself" if r.tension != "none" else ""] if x)
        print(f"\n{r.shape_id} {r.name_el} | {r.zone}, clock {r.clock or 'centre'} | {r.timing or 'no sourced timing'}{' | ' + extra if extra else ''}")
        for m in r.meanings:
            print(f"    [{m.tone}] {m.text_el} ({m.source})")
    for c in s.combinations:
        print(f"\ncombined {' + '.join(c.shape_ids)}: [{c.tone}] {c.text_el} ({c.source})")
    for good, bad in s.tensions:
        print(f"\ntension: {good} against {bad}")


def explain(args, config) -> int:
    show_strategy(interpret(load_shapes(args.shapes), KnowledgeBase(), config))
    return 0


def load_shapes(path: Path) -> Detection:
    try:
        return Detection.model_validate_json(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise KafemanteiaError(f"Cannot read shapes from {path}: {error}") from error


def show_reading(result: Result, kb: KnowledgeBase, lang: str, trace: bool) -> None:
    print("\n" + (result.reading.text or SILENT[lang]) + "\n")
    print(NOTE[lang])
    print("\n" + say("saw", lang))
    for item in seen_list(result, kb):
        maybe = f" ({say('or', lang)}: {', '.join(item['or_maybe'])})" if item["or_maybe"] else ""
        sure = "" if item["confidence"] is None else f"{item['confidence']:.0%}"
        print(f" {'*' if item['used'] else ' '} {sure:>4}  {item['name']}{maybe}, {item['place']}")
    print(say("saw_help", lang))
    if trace:
        print("\n" + say("trace", lang))
        names = {r.shape_id: r for r in result.strategy.symbols}
        for s in result.reading.sentences:
            print(f" - {s.text}\n     " + "; ".join(names[i].name_el if i in names else i for i in s.shape_ids))
        for r in result.strategy.symbols:
            for m in r.meanings:
                print(f"   {r.name_el}: «{m.text_el}» {kb.sources[m.source].url}")
    if result.reading.leftover_problems:
        print(say("leftover", lang), *result.reading.leftover_problems, sep="\n - ", file=sys.stderr)


def read(args, config) -> int:
    claude, kb = Claude(config), KnowledgeBase()
    if args.shapes:
        detection = load_shapes(args.shapes)
    else:
        print(say("privacy", args.lang), file=sys.stderr)
        detection = seen(args, config, claude)
        if detection is None:
            return 1
    result = tell(detection, kb, claude, config, args.lang, args.name)
    show_reading(result, kb, args.lang, args.trace)
    if args.out:
        args.out.write_text(result.model_dump_json(indent=2), encoding="utf-8")
    print(cost(claude, args.lang), file=sys.stderr)
    return 0


def serve(args, config) -> int:
    import uvicorn

    from .web import cup_app, home_address
    passcode = os.environ.get("KAFEMANTEIA_PASSCODE") or f"{secrets.randbelow(10**6):06}"
    print(say("serve", args.lang, url=f"http://{home_address()}:{args.port}", passcode=passcode))
    uvicorn.run(cup_app(config, passcode), host="0.0.0.0", port=args.port, log_level="warning")
    return 0


def eval_prepare(args, config, store) -> int:
    """Check each new cup's photos and store them the way the model will see them, so that boxes line up."""
    claude, bad = None if args.no_framing else Claude(config), 0
    for cup in store.cups():
        if store.prepared(cup):
            continue
        print(cup)
        ready = intake(photos.find_photos(store.cup_folder(cup))[0], config, claude, args.lang)
        if ready:
            photos.keep(ready, store.cup_folder(cup) / "prepared")
        else:
            bad += 1
    print(f"{sum(bool(store.prepared(c)) for c in store.cups())} cups ready, {bad} need new photos.")
    return 1 if bad else 0


def eval_split(args, config, store) -> int:
    test = store.draw_split(args.few)
    print(f"Test cups, locked: {', '.join(test)}\nDo not look at the app's mistakes on them.")
    return 0


def eval_label(args, config, store) -> int:
    import uvicorn

    from .web import label_app
    print(f"Open http://localhost:{args.port} (Ctrl+C to stop)")
    uvicorn.run(label_app(store), host="127.0.0.1", port=args.port, log_level="warning")
    return 0


def eval_run(args, config, store) -> int:
    folder = evaluate.run(store, args.set, config, args.max_usd)
    print("\n" + evaluate.report(store, folder, config))
    return 0


def eval_report(args, config, store) -> int:
    print(evaluate.report(store, args.results, config))
    return 0


def eval_learn(args, config, store) -> int:
    learned = evaluate.learn(store, args.results, config)
    print(f"data/learned.json now holds hints for {len(learned)} symbols. Run the dev cups again to see if they help.")
    return 0


def add_eval_commands(parser) -> None:
    commands = parser.add_subparsers(required=True)
    for name, action, text in [
        ("prepare", eval_prepare, "1. check the photos in eval/photos/<cup>/ and store the versions to label"),
        ("split", eval_split, "2. draw the test cups at random and lock them"),
        ("label", eval_label, "3. open the labelling page"),
        ("run", eval_run, "4. let the app read the labelled cups and report (costs money)"),
        ("report", eval_report, "show the report of an earlier run"),
        ("learn", eval_learn, "turn corrections from development cups into better hints for the vision step"),
    ]:
        p = commands.add_parser(name, help=text, description=text)
        p.set_defaults(run=lambda args, config, action=action: action(args, config, evaluate.Store()))
        p.add_argument("--lang", choices=["el", "en"], default="en")
        if name == "prepare":
            p.add_argument("--no-framing", action="store_true", help="only the checks that need no API key")
        if name == "split":
            p.add_argument("--few", action="store_true", help="draw a third of the cups although there are fewer than 30")
        if name == "label":
            p.add_argument("--port", type=int, default=8001)
        if name == "run":
            p.add_argument("--set", choices=["dev", "test"], default="dev")
            p.add_argument("--max-usd", type=float, default=30, help="stop starting new cups after this much (default 30)")
        if name in ("report", "learn"):
            p.add_argument("results", type=Path, help="a folder under eval/results/")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="kafemanteia", description="Reads Greek coffee cups. For entertainment only.")
    commands = parser.add_subparsers(required=True)
    p = commands.add_parser("check", help="check photos of a cup")
    p.add_argument("folder", type=Path, nargs="?")
    p.add_argument("--no-framing", action="store_true", help="only the checks that need no API key")
    p.set_defaults(run=check)
    p = commands.add_parser("detect", help="list the shapes in the cup as JSON")
    p.add_argument("folder", type=Path, nargs="?")
    p.add_argument("--out", type=Path, help="write the JSON to this file")
    p.set_defaults(run=detect)
    p.add_argument("--keep-photos", type=Path, metavar="DIR", help="keep the checked photos here (default: nothing is saved)")
    p = commands.add_parser("read", help="read a cup")
    p.add_argument("folder", type=Path, nargs="?")
    p.add_argument("--name", help="what to call the drinker")
    p.add_argument("--shapes", type=Path, help="start from saved shapes instead of photos")
    p.add_argument("--trace", action="store_true", help="show the symbol and source behind every sentence")
    p.add_argument("--out", type=Path, help="write everything except the photos to this JSON file")
    p.add_argument("--keep-photos", type=Path, metavar="DIR", help="keep the checked photos here (default: nothing is saved)")
    p.set_defaults(run=read)
    p = commands.add_parser("serve", help="open the web page for phones on the same Wi-Fi")
    p.add_argument("--port", type=int, default=8000)
    p.set_defaults(run=serve)
    p = commands.add_parser("explain", help="show the scoring table for saved shapes")
    p.add_argument("shapes", type=Path, help="JSON written by: kafemanteia detect --out")
    p.set_defaults(run=explain)
    for p in commands.choices.values():
        p.add_argument("--lang", choices=["el", "en"], default="el")
    add_eval_commands(commands.add_parser("eval", help="labels, test set and metrics"))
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
