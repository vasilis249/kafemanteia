"""Builds scan/data.json for the web page from data/ and config.toml. Run it after any change there.

    python tools/build_scan.py
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from kafemanteia import load_config  # noqa: E402
from kafemanteia.knowledge import KnowledgeBase  # noqa: E402
from kafemanteia.reading import forbidden_topics  # noqa: E402
from kafemanteia.strategy import TIER_RANK  # noqa: E402


ENGLISH = json.loads((ROOT / "scan/meanings_en.json").read_text())  # our translation, keyed by the exact quote


def lines(file: str) -> dict:
    return {k: v for k, v in json.loads((ROOT / "scan" / file).read_text()).items() if k != "_"}


def meaning(m) -> dict:
    out = {"text": m.text_el, "en": ENGLISH[m.text_el], "tone": m.tone, "source": m.source}
    return out | {k: v for k, v in {"attribute": m.attribute, "zones": m.zones, "kind": m.kind if m.kind == "advice" else None}.items() if v}


def build() -> dict:
    kb, config = KnowledgeBase(), load_config()
    convention = kb.conventions[config["strategy"]["zone_convention"]]

    def allowed(symbol) -> list[dict]:
        """The page has no second check on its sentences, so words on a forbidden topic are taken out here."""
        if forbidden_topics(symbol.name_el):
            return []
        return [meaning(m) for m in symbol.meanings if not m.restricted and m.attribute != "unchecked" and not forbidden_topics(m.text_el)]

    return {
        "symbols": {s.id: {"name": s.name_el, "name_en": s.name_en, "meanings": allowed(s)} for s in kb.symbols.values()},
        "sources": {i: {"title": s.title, "url": s.url, "rank": TIER_RANK[s.tier], "lineage": s.lineage} for i, s in kb.sources.items()},
        "rules": {zone: {"timing": next((r.timing for r in rules if r.timing), None)} for zone, rules in convention.rules.items()},
        "combinations": [{"symbols": c.symbols, "effect": c.effect, "text": c.text_el, "en": ENGLISH[c.text_el], "tone": c.tone, "source": c.source}
                         for c in kb.combinations if not c.restricted],
        "weights": config["weights"],
        "limits": {k: config["reading"][k] for k in ("min_symbols", "max_symbols")} | {"neighbour_hours": config["strategy"]["neighbour_hours"]},
        "photo": config["scan"],
        "voice": lines("voice.json"),
        "voice_en": lines("voice_en.json"),
    }


if __name__ == "__main__":
    target = ROOT / "scan/data.json"
    target.write_text(json.dumps(build(), ensure_ascii=False, separators=(",", ":")) + "\n")
    print(f"{target.relative_to(ROOT)}: {target.stat().st_size // 1024} KB")
