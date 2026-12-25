"""Reopen every source page and confirm that each quote in data/ is really there.

    python tools/check_sources.py
"""

import html
import re
import sys
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

from kafemanteia.knowledge import KnowledgeBase


def page_text(raw: str) -> str:
    raw = re.sub(r"(?is)<(script|style|noscript)\b.*?</\1>", " ", raw)
    raw = re.sub(r"(?i)<(br|/p|/div|/li|/h\d|/tr)\b[^>]*>", "\n", raw)
    return squash(html.unescape(re.sub(r"<[^>]+>", "", raw)))


def squash(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def fetch(url: str) -> str:
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (source check)"})
    with urllib.request.urlopen(request, timeout=40) as response:
        return page_text(response.read().decode("utf-8", "replace"))


def main() -> int:
    kb = KnowledgeBase()
    needed = sorted({source for _, source, _ in kb.quotes})

    def get(source_id):
        try:
            return fetch(kb.sources[source_id].url)
        except OSError as error:
            print(f"  could not open {source_id}: {error}")
            return None

    with ThreadPoolExecutor(8) as pool:
        pages = dict(zip(needed, pool.map(get, needed)))

    found, missing = Counter(), []
    for where, source, quote in kb.quotes:
        if pages[source] and squash(quote) in pages[source]:
            found[source] += 1
        else:
            missing.append((where, source, quote))
    for source in needed:
        print(f"{source:14} {found[source]:4} quotes found on {kb.sources[source].url[:70]}")
    print(f"TOTAL {sum(found.values())} of {len(kb.quotes)} quotes confirmed")
    for where, source, quote in missing:
        print(f"  MISSING {where} [{source}]: {quote[:90]}")
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
