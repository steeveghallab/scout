"""licorne_society — Licorne Society startup lists (active track).

Static server-rendered HTML, no browser needed. Scrapes the "French unicorns"
list only (the one verified live 2026-09-13) — licornesociety.com has
several other list pages (Web3, Made in France, Impact 40/120, Next40/FT120)
under the same /startup-lists/<slug> pattern, not yet added.

The passive-track plugin of the same name (src/discovery/sources/passive/
licorne_society.py) targets a DNS-dead subdomain and stays dead for job
search — this is a separate source hitting the live root domain for company
data instead. See docs/dead-sources.md.
"""

import re

import requests
import urllib3
from bs4 import BeautifulSoup

from discovery.sources.active._base import load_cache, save_cache

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

SOURCE_NAME = "licorne_society"
SOURCE_TIER = "core"
NEEDS_BROWSER = False

_LIST_URL = "https://www.licornesociety.com/startup-lists/licornes-francaises"
_LIST_SLUG = "licornes-francaises"
_SECTION_ANCHOR_ID = "liste-des-licornes-en-france"


def fetch(config: dict) -> list[dict]:
    cache_dir = config.get("cache_active_dir", "cache/active")
    cached = load_cache(cache_dir, SOURCE_NAME)
    if cached is not None:
        return cached

    try:
        resp = requests.get(
            _LIST_URL,
            headers={"User-Agent": "Mozilla/5.0 (scout-job-tool/1.0)"},
            timeout=config.get("network", {}).get("timeout_scraper", 15),
            verify=False,
        )
        resp.raise_for_status()
    except Exception as exc:
        print(f"  WARN [{SOURCE_NAME}]: fetch error — {exc}")
        return []

    soup = BeautifulSoup(resp.text, "lxml")
    anchor = soup.find(id=_SECTION_ANCHOR_ID)
    if not anchor:
        print(f"  WARN [{SOURCE_NAME}]: anchor heading not found — page structure may have changed")
        return []

    records = []
    for sib in anchor.find_next_siblings():
        if sib.name == "h2":
            # Next section — e.g. "companies that are NOT (or no longer) unicorns".
            # Explicitly excluded, not a parsing failure.
            break
        if sib.name != "h3":
            continue

        name = sib.get_text(strip=True)
        if not name:
            continue
        slug = sib.get("id", "")

        desc_parts = []
        for p_sib in sib.find_next_siblings():
            if p_sib.name in ("h2", "h3"):
                break
            if p_sib.name == "p":
                text = p_sib.get_text(" ", strip=True)
                if text:
                    desc_parts.append(text)
        full_text = " ".join(desc_parts)
        full_text = re.sub(r"[​-‏﻿]", "", full_text).strip()

        m = re.search(r"Valorisation estimée\s*:?\s*([^.]+)", full_text, re.I)
        valuation = m.group(1).strip() if m else None

        records.append({
            "name": name,
            "domain": None,  # not disclosed on this list page
            "location": "France",
            "valuation": valuation,
            "industry_tags": [],
            "description": full_text[:500] or None,
            "source": SOURCE_NAME,
            "source_list": _LIST_SLUG,
            "source_url": f"{_LIST_URL}#{slug}" if slug else _LIST_URL,
            "raw_data": {"name": name, "text": full_text},
        })

    save_cache(cache_dir, SOURCE_NAME, records)
    if records:
        print(f"  OK [{SOURCE_NAME}]: {len(records)} companies")
    else:
        print(f"  SUSPECT [{SOURCE_NAME}]: 0 companies parsed — page structure may have changed")
    return records
