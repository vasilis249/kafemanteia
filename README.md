# Kafemanteia

Reads Greek coffee cups from photos and tells the drinker's fortune in the Greek tradition.

**For entertainment only.** This is folklore. The readings are not predictions and have no scientific basis.

## Status

| Step | What | State |
|---|---|---|
| 0 | Rules, config, skeleton | done |
| 1 | Knowledge base of symbols and cup zones | done |
| 2 | Photo intake and quality checks | built; thresholds provisional until tried on real cups |
| 3 | Pattern detection | built; **never run on a real cup yet** (needs an API key and a full photo set) |
| 4 | Interpretation strategy | done |
| 5 | The reading | built; **no reading by the model yet** (needs an API key) |
| 6 | Evaluation and labelling tool | built; **no results yet**, needs your labelled cups |
| 7 | Mobile web page | next |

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

```
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
```

From Step 2 on, the app also needs a Claude API key in the `ANTHROPIC_API_KEY` environment variable.
