# Kafemanteia

Reads Greek coffee cups from photos and tells the drinker's fortune in the Greek tradition.

**For entertainment only.** This is folklore. The readings are not predictions and have no scientific basis.

## Status

All seven steps are built. **The app has not read a real cup yet**: it was built without an API key and without
photos of a full cup. The tests use drawn cups and hand-written answers, so they prove the plumbing and the rules, not
the quality.

| Step | What | Tested so far | Still open |
|---|---|---|---|
| 1 | Knowledge base | every quote found on its source page | a second independent source for most symbols |
| 2 | Photo intake | on drawn cups and one real photo | thresholds are provisional |
| 3 | Shape detection | merging, cleaning, request format | whether it sees shapes well |
| 4 | Interpretation strategy | fully | the weights are a guess to be tuned |
| 5 | The reading | checks and rewrite | the voice, judged by a Greek ear |
| 6 | Evaluation | arithmetic, locking, labelling page | 30 labelled cups |
| 7 | Phone page | in an emulated phone browser | on a real phone |
| + | iPhone app, `ios/` (Xcode) | see [ios/README.md](ios/README.md) | real iPhone, camera, App Store |
| + | Scanner without a key, `scan/` and `app/` | in an emulated phone browser, on one real cup | how well it names figures in real cups |

## The knowledge base

`data/` holds 191 symbols with 566 meanings, each an exact quote from a web page we opened. 190 have a source;
the path is `unverified`. `python tools/check_sources.py` reopens the pages and confirms every quote.

Know its limits:

- **It rests mostly on one list.** 539 of the 566 meanings come from one astrology site. Two other sites print
  a shorter version of it, so they are not counted as extra support. Only 21 symbols have a second, independent source.
- We found no academic list of symbols. The academic source we use is about the practice, not about meanings.
- The descriptions of what a shape looks like, and its lookalikes, are ours (`editorial`), not tradition.
- We judged the tone of each meaning (positive, negative, neutral). The sources do not label it.
- No source we opened says what the saucer stands for.

To photograph a cup, see [docs/shooting-guide.md](docs/shooting-guide.md).

## Setup

Needs Python 3.12 or newer. The app runs on your own computer.

```
python3 -m venv .venv
. .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
pytest                          # needs no API key
export ANTHROPIC_API_KEY=...    # Windows: set ANTHROPIC_API_KEY=...
```

## Use

| Command | What it does |
|---|---|
| `kafemanteia check FOLDER` | Are these photos good enough? With `--no-framing` it needs no API key |
| `kafemanteia read FOLDER` | Photos in, reading out. `--trace` shows the symbol and source behind each sentence, `--lang en` for English |
| `kafemanteia detect FOLDER --out shapes.json` | Only the shapes, as JSON |
| `kafemanteia explain shapes.json` | The scoring table for saved shapes. No API key, no cost |
| `kafemanteia serve` | The page for phones on the same Wi-Fi. Prints an address and a passcode |
| `kafemanteia eval --help` | Labels, test set, metrics. See [docs/evaluation.md](docs/evaluation.md) |

Without `FOLDER`, `read` and `check` ask for each photo. Settings are in `config.toml`.

**Cost.** Each command prints about what it spent. We expect roughly $1 per cup, but this has not been measured.

## The scanner without a key

`scan/` reads a cup with no API key and no server, so it can run on GitHub Pages. The customer page in `app/` uses it in
Greek and English. It has no page of its own. A small network in the
browser looks for 54 figures, the rules of step 4 choose the sourced meanings, and the text is put together from lines we
wrote. The photo never leaves the phone.

It is much weaker than a vision model. When it names something, it is right about half the time, so it always says how
strong the likeness is and lets the person correct it. Numbers and limits: [docs/scan.md](docs/scan.md).

## Privacy

- Photos stay in memory. The app writes no copy to disk unless you ask (`--keep-photos`, or the box on the page). It
  never touches your original files. The evaluation is the exception: `eval prepare` stores copies under `eval/photos/`.
- Location data is removed before anything is sent.
- Photos go to Anthropic's Claude API. For this model Anthropic keeps API inputs for up to 30 days. We cannot delete
  that copy.
- The phone page uses plain HTTP with a passcode. Use it on your home network only.

## Good to know

- If the model declines a request, the API retries it on another Claude model. The app says so when it happens, and
  such cups are left out of the evaluation.
- The readings stay away from death, illness, pregnancy, legal matters, investments and gambling. Meanings on
  these topics are never passed on, and every sentence is checked again for such words.
