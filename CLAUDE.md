# Kafemanteia

Reads Greek coffee cups from photos and tells the drinker's fortune in the Greek tradition.
It is folklore entertainment. Never claim, in the app or the docs, that predictions are real or
scientifically valid.

Python, the Claude API with vision, key from `ANTHROPIC_API_KEY`. Model and tunable numbers live in
`config.toml`. The product is the iPhone app in `ios/` (Xcode, for the App Store). The web page in `app/` came first.

## Core rule: SEEING and INTERPRETING are separate

- The vision step (`detect.py`) only describes shapes. It never receives or returns meanings or tones.
- The strategy step (`strategy.py`) is plain code. No AI call.
- The writer (`reading.py`) gets the strategy result only. It never gets the photos.

## Working method

- One step at a time. After each step: run the tests, show the owner real output, commit, then **stop and wait
  for their OK**.
- Say plainly when something does not work or falls short. Never replace a missing result with a made-up one.
- Add a dependency only in the step that first uses it.

## Knowledge base (`data/`)

- Never invent a meaning or a source. Open the source page before recording it; a search summary is not a source.
- Each meaning has a source URL and a short exact quote. Mark gaps `unverified`.
- When sources disagree, keep every version.
- Tag each source: academic, book, press or popular site. Copies of one list count as one source.
- Visual descriptions and lookalikes we write ourselves are marked `editorial`.
- After any change to a quote or source, run `python tools/check_sources.py`.
- A pair of neighbouring symbols has a combined meaning only if a source says so.

## Detection

- Views: from above, handle side, opposite side, left wall, right wall, saucer. 4 to 6 photos.
- Clock positions are read from above, with the **handle at 6** (left wall = 9, right wall = 3).
- Zones: `rim`, `walls`, `bottom`, `handle`, `saucer`.
- Output is JSON only. Each shape: what is literally visible, top 3 candidates, zone, clock position, size,
  dark grounds or white space, confidence 0-1, pixel box.
- Include lines, paths, dots, clusters and empty areas.
- 3 runs per cup; keep shapes found in at least 2. `unclear` is a valid answer: never force a match.

## The reading

- Natural Greek, the voice of a warm, witty older woman reading cups at her kitchen table. English optional.
- Overall mood, past/present, near future, one piece of advice, closing wish. 200-300 words.
- Every statement ties to a detected symbol and its place in the cup. No generic horoscope lines.
- Conflicting symbols become a tension or a choice.
- A "What I saw" view lists symbols, locations and confidence.

## Limits

- No predictions about death, illness, pregnancy, legal outcomes, or investments and gambling. Such meanings are
  kept in the data, flagged `restricted`, and never reach a reading.
- Negative symbols become gentle caution, never fear.
- Always show the short "for entertainment" note.
- Photos stay in memory; the app writes no copy to disk unless the user opts in. Never touch the originals.
- The privacy note must say that Anthropic keeps API inputs for up to 30 days for this model. We cannot delete
  that copy. This is for `web/` and the command line; `ios/`, `app/` and `scan/` send nothing, and their policies say so.
- `ios/` and `app/` do not say how readings are made, except one line in the privacy policy (AI on the device).
- Never commit photos or keys.

## Evaluation

- Target: 30 labelled cups, 10 held back as the test set, drawn at random and locked before any tuning.
- **Never tune on the 10 test cups**, and do not look at their errors to change prompts, data or weights.
- The owner labels a cup before seeing the app's answer.
- Report precision, recall, agreement across runs and share of traceable statements, always with counts.

## Structure

```
config.toml              model, weights, thresholds (values marked PROVISIONAL were set without real cups)
data/                    symbols.json zones.json combinations.json sources.json
                         learned.json: hints from the owner's corrections, written by `eval learn`
kafemanteia/
  __init__.py            load_config()
  knowledge.py           load and validate data, meaning-free vocabulary
  claude.py              the only place that calls the API
  photos.py              quality checks, contrast copy; photos stay in memory
  detect.py              vision runs and merging: SEEING
  strategy.py            scoring, timing, conflicts: INTERPRETING
  reading.py             Greek text and its checks
  cup.py                 one cup from start to finish, shared by all front ends
  evaluate.py            labels, locked test set, metrics, learning
  cli.py                 command line
  web.py                 servers for the two pages in web/ (index.html for phones, label.html)
scan/                    the scanner that needs no key, used by app/. It has no page of its own. No server, nothing is sent. See docs/scan.md
  see.js                 SEEING: finds the cup, the grounds and the figures. Knows names only
  net.bin net.json       the small network that names 54 figures, made by tools/net/
  tell.js voice.json     INTERPRETING: the rules of strategy.py and our Greek lines (editorial)
  voice_en.json meanings_en.json   the English of our lines and of every quote, translated by us (editorial)
  data.json              made from data/ and config.toml by tools/build_scan.py. Never edit it by hand
  page.js                the steps on screen, for app/index.html
app/                     customer page in Greek and English, with the scanner, terms and privacy. Sends nothing anywhere
  index.html el.js       the page with its English text, and the Greek for each line of it
  app.js                 language, one free reading per device, confirm screen, test purchases, consent, past readings. OWNER must be filled in before going live
ios/                     the iPhone app: Kafemanteia.xcodeproj. Start with ios/README.md. GitHub builds it on a Mac (.github/workflows/ios.yml)
  Kafemanteia/Scanner/   See.swift is scan/see.js in Swift: change both together. Tell.swift runs scan/tell.js itself
  Kafemanteia/Model/     purchases, one free reading per phone, past readings, language
  Kafemanteia/Resources/ content.json: owner (must be filled in), terms, privacy policy. el.json: the Greek for every English text
tools/build_policy.py    rebuilds app/iphone.html, the web copy of the policy that Apple asks for. Run it after any change in those two
tools/expect_ios.js      what see.js sees in the drawn cup, for the Swift test (ios/KafemanteiaTests/expected.json)
tools/check_sources.py   reopens every source page and confirms each quote
tools/build_scan.py      rebuilds scan/data.json. Run it after any change in data/, voice.json or config.toml
tools/net/               how the network was trained and measured (needs tensorflow-cpu, which nothing else uses)
docs/                    shooting-guide.md, evaluation.md, scan.md
eval/                    split.json, labels/, results/; photos/ is gitignored
tests/                   run with `pytest`; no API key needed. Drawn cups and hand-written answers only
```

## Still open

- Nothing has run against the real API yet. Do that before tuning anything.
- The iPhone app has run in the simulator only: no real phone, camera or App Store purchase yet.
- The key-free scanner has seen one real cup, and named nothing in it. `strategy.py` and `tell.js` must stay in step
  (`tests/test_scan.py` compares them).
- Thresholds in `[photos]` and `[detection]` need real cups.
