"""frenchtech120 — Numeum's French Tech 120/Next40/Green20 directory (active track).

Server-rendered HTML despite looking JS-heavy at a glance — verified live
2026-09-13 with a plain `requests` call (no Playwright): page 1 returned the
same 30 company cards both via plain request and via a full Playwright
render, so this does not need a browser.

Triggered by la_french_tech.py (passive track) being dead for job search —
its own domain has no listings, but "La French Tech" as an official label
has this separate, independent directory. See docs/dead-sources.md.

Each card exposes name, description, and — unlike licorne_society.py — the
company's own website URL, which solves the domain-resolution problem
directly (see root CLAUDE.md "Open questions" §1).
"""

import re

import requests
import urllib3
from bs4 import BeautifulSoup

from discovery.sources.active._base import load_cache, norm_domain, save_cache

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

SOURCE_NAME = "frenchtech120"
SOURCE_TIER = "core"
NEEDS_BROWSER = False

_BASE_URL = "https://frenchtech120.numeum.fr/annuaire/french-tech-120/"
_MAX_PAGES = 20  # safety cap; the directory has 8 pages as of 2026-09-13


def fetch(config: dict) -> list[dict]:
    cache_dir = config.get("cache_active_dir", "cache/active")
    cached = load_cache(cache_dir, SOURCE_NAME)
    if cached is not None:
        return cached

    timeout = config.get("network", {}).get("timeout_scraper", 15)
    headers = {"User-Agent": "Mozilla/5.0 (scout-job-tool/1.0)"}
    records = []
    seen_ids = set()

    for page in range(1, _MAX_PAGES + 1):
        url = _BASE_URL if page == 1 else f"{_BASE_URL}?p={page}"
        try:
            resp = requests.get(url, headers=headers, timeout=timeout, verify=False)
            resp.raise_for_status()
        except Exception as exc:
            print(f"  WARN [{SOURCE_NAME}]: fetch error on page {page} — {exc}")
            break

        soup = BeautifulSoup(resp.text, "lxml")
        cards = soup.select('div.card[id^="company-"]')
        if not cards:
            break

        for card in cards:
            card_id = card.get("id", "")
            if card_id in seen_ids:
                continue
            seen_ids.add(card_id)

            name_el = card.select_one(".link-name")
            name = name_el.get_text(strip=True) if name_el else None
            if not name:
                continue

            desc_el = card.select_one(".link-desc")
            description = desc_el.get_text(" ", strip=True) if desc_el else None
            # Strip the trailing "[voir plus]" link text that bleeds into get_text()
            if description:
                description = re.sub(r"\s*\[voir plus\]\s*$", "", description).strip()

            url_el = card.select_one('a[itemprop="url"]')
            website = url_el.get("href") if url_el else None

            tags = [a.get_text(strip=True) for a in card.select("a.badge") if a.get_text(strip=True)]

            records.append({
                "name": name,
                "domain": norm_domain(website),
                "website": website,
                "location": None,  # not on the card; would need the detail page
                "valuation": None,
                "industry_tags": tags,
                "description": description,
                "source": SOURCE_NAME,
                "source_list": "french-tech-120",
                "source_url": f"{_BASE_URL}?p={page}",
                "raw_data": {"card_id": card_id, "name": name, "website": website, "tags": tags},
            })

        # Stop once we've walked past the real last page (site redirects/repeats
        # content rather than 404ing past the end).
        pagination_links = soup.select("ul.pagination a.page-link")
        max_page_seen = max(
            (int(a.get_text(strip=True)) for a in pagination_links if a.get_text(strip=True).isdigit()),
            default=page,
        )
        if page >= max_page_seen:
            break

    save_cache(cache_dir, SOURCE_NAME, records)
    if records:
        print(f"  OK [{SOURCE_NAME}]: {len(records)} companies")
    else:
        print(f"  SUSPECT [{SOURCE_NAME}]: 0 companies parsed — page structure may have changed")
    return records
