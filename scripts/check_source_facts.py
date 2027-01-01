"""
scripts/check_source_facts.py — check that each fact of config/sources.yaml is on its proof.

For each proof of each fact: its page is downloaded (waiting between two requests to the same host as
the source's wait_seconds says, else waits.pause_between_requests_seconds), and loaded in the browser
when the plain page lacks the quote; a backlog ID is read in docs/backlog/<folder>/<ID>.md, a commit in
`git show <commit>`. Prints each fact OK or NOT FOUND (spaces ignored). Exit code 1 when one is NOT FOUND.

Usage:
    python scripts/check_source_facts.py [--source <name>]
"""

import argparse
import html
import re
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "src"))

from certificates import use_own_certificates  # noqa: E402
from config import load_config, source_facts  # noqa: E402
from discovery.base import check_settings  # noqa: E402
from discovery.browser import fetch_rendered  # noqa: E402


def _squeeze(text: str) -> str:
    return re.sub(r"\s+", "", text)


def _has(quote: str, page: str) -> bool:
    """True when the quote is in the page's text or its source, spaces ignored. A feed is read as XML."""
    words = BeautifulSoup(page, "xml" if page.lstrip().startswith("<?xml") else "lxml").get_text(" ")
    return _squeeze(quote) in _squeeze(words) or _squeeze(quote) in _squeeze(html.unescape(page))


class _Pages:
    """Reads proof pages, waiting between two requests to the same host."""

    def __init__(self, waits: dict, identify_as: str):
        self.waits = waits
        self.identify_as = identify_as
        self.last: dict[str, float] = {}

    def _wait(self, url: str, seconds: float) -> None:
        host = (urlparse(url).hostname or "").lower()
        last = self.last.get(host)
        if last is not None and seconds - (time.monotonic() - last) > 0:
            time.sleep(seconds - (time.monotonic() - last))
        self.last[host] = time.monotonic()

    def found(self, proof: dict, wait: float) -> bool:
        quote = proof["quote"]
        if proof.get("backlog"):
            return any(_has(quote, path.read_text(encoding="utf-8"))
                       for path in (ROOT / "docs" / "backlog").glob(f"*/{proof['backlog']}.md"))
        if proof.get("commit"):
            shown = subprocess.run(["git", "show", proof["commit"]], cwd=ROOT, capture_output=True,
                                   text=True, encoding="utf-8", errors="replace")
            return shown.returncode == 0 and _squeeze(quote) in _squeeze(shown.stdout)
        url = proof["url"]
        self._wait(url, wait)
        try:
            resp = requests.get(url, headers={"User-Agent": self.identify_as},
                                timeout=self.waits["website_seconds"])
            resp.raise_for_status()
            if _has(quote, resp.text):
                return True
        except requests.RequestException as e:
            print(f"  {url}: {e}; trying the browser")
        self._wait(url, wait)
        try:
            return _has(quote, fetch_rendered(url, waits=self.waits))
        except Exception as e:
            print(f"  {url}: browser failed: {e}")
            return False


def check(sources: dict, waits: dict, identify_as: str) -> list[tuple[str, str, str, bool]]:
    """(source, fact, where the proof is, quote found) for each proof of each fact."""
    pages = _Pages(waits, identify_as)
    results = []
    for name, entry in sources.items():
        wait = entry.get("wait_seconds")
        wait = waits["pause_between_requests_seconds"] if wait is None else wait
        for fact_name, fact in source_facts(entry).items():
            if not isinstance(fact, dict):
                continue
            for proof in fact.get("proof") or []:
                where = proof.get("url") or proof.get("backlog") or proof.get("commit")
                results.append((name, fact_name, where, pages.found(proof, wait)))
    return results


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Check each fact of config/sources.yaml against its proof.")
    parser.add_argument("--source", help="Check this source only")
    args = parser.parse_args(argv)
    use_own_certificates()
    config = load_config()
    try:
        check_settings(config)
    except ValueError as e:
        sys.exit(f"ERROR: {e}")
    sources = config["sources"]
    if args.source:
        if args.source not in sources:
            parser.error(f"'{args.source}' is not in config/sources.yaml")
        sources = {args.source: sources[args.source]}
    results = check(sources, config["waits"], config["identify_as"])
    for name, fact_name, where, found in results:
        print(f"{'OK' if found else 'NOT FOUND':<10} {name:<20} {fact_name:<13} {where}")
    missing = sum(1 for *_, found in results if not found)
    print(f"{len(results)} proofs checked, {missing} NOT FOUND")
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
