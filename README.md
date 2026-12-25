# Kafemanteia

Reads Greek coffee cups from photos and tells the drinker's fortune in the Greek tradition.

**For entertainment only.** This is folklore. The readings are not predictions and have no scientific basis.

## Status

| Step | What | State |
|---|---|---|
| 0 | Rules, config, skeleton | done |
| 1 | Knowledge base of symbols and cup zones | next |
| 2 | Photo intake and quality checks | |
| 3 | Pattern detection | |
| 4 | Interpretation strategy | |
| 5 | The reading | |
| 6 | Evaluation and labelling tool | |
| 7 | Mobile web page | |

## Setup

```
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
```

From Step 2 on, the app also needs a Claude API key in the `ANTHROPIC_API_KEY` environment variable.
