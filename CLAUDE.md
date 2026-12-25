# Kafemanteia

Reads Greek coffee cups from photos and tells the drinker's fortune in the Greek tradition.
It is folklore entertainment. Never claim, in the app or the docs, that predictions are real or
scientifically valid.

Python, the Claude API with vision, key from `ANTHROPIC_API_KEY`. Model and tunable numbers live in
`config.toml`. Command line first, mobile web page last.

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
  that copy.
- Never commit photos or keys.

## Evaluation

- Target: 30 labelled cups, 10 held back as the test set, drawn at random and locked before any tuning.
- **Never tune on the 10 test cups**, and do not look at their errors to change prompts, data or weights.
- The owner labels a cup before seeing the app's answer.
- Report precision, recall, agreement across runs and share of traceable statements, always with counts.

## Structure

```
config.toml              model, weights, thresholds
data/                    symbols.json zones.json combinations.json sources.json   (Step 1)
kafemanteia/
  __init__.py            load_config()
  knowledge.py           load and validate data, meaning-free vocabulary          (Step 1)
  claude.py              the only place that calls the API                        (Step 2)
  photos.py              quality checks, contrast copy; photos stay in memory     (Step 2)
  cli.py                 command line                                             (Step 2)
  detect.py              vision runs and merging: SEEING                          (Step 3)
  strategy.py            scoring, timing, conflicts: INTERPRETING                 (Step 4)
  reading.py             Greek text and its checks                                (Step 5)
  cup.py                 one cup from start to finish, shared by all front ends      (Step 5)
  evaluate.py            metrics                                                  (Step 6)
  web.py                 labelling page (Step 6), mobile page (Step 7)
web/                     HTML pages                                               (Steps 6-7)
tools/check_sources.py   reopens every source page and confirms each quote            (Step 1)
docs/shooting-guide.md   how to photograph a cup                                  (Step 1)
eval/                    split.json, labels/, results/; photos/ is gitignored     (Step 6)
tests/                   run with `pytest`; no API key needed
```
