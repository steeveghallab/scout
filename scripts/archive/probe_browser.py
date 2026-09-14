"""
scripts/probe_browser.py — Playwright DOM probe for NEEDS_BROWSER sources.

Run this manually to inspect what each JS-heavy site renders.
Output is saved to scripts/probe_results.txt so you can share it.

Usage:
    python scripts/probe_browser.py [--source <name>]
    python scripts/probe_browser.py   # probes all 10 sources

Sources: wttj, working_nomads, dynamite_jobs, germantechjobs_de,
         swissdevjobs_ch, jobtic_ch, manfred, shakers, fourday_week, joinup_ch
"""

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

try:
    from discovery.browser import fetch_rendered, BrowserNotAvailableError
    from bs4 import BeautifulSoup
except ImportError as e:
    print(f"Import error: {e}")
    print("Make sure you're running from the project root with the correct venv.")
    sys.exit(1)

SOURCES = {
    "wttj": {
        "url": "https://www.welcometothejungle.com/en/jobs?query=product+manager",
        "job_hints": ["/job", "/position", "/offer", "/jobs/"],
        "wait_for": "li[data-testid='search-results-list-item']",
    },
    "working_nomads": {
        "url": "https://www.workingnomads.com/jobs?category=product-management",
        "job_hints": ["/job", "/jobs/", "/remote-jobs/"],
        "wait_for": None,
    },
    "dynamite_jobs": {
        "url": "https://www.dynamitejobs.com/remote-jobs",
        "job_hints": ["/job", "/position", "/remote-jobs/"],
        "wait_for": None,
    },
    "germantechjobs_de": {
        "url": "https://germantechjobs.de/jobs/product-manager",
        "job_hints": ["/job", "/jobs/", "/stelle", "/position"],
        "wait_for": None,
    },
    "swissdevjobs_ch": {
        "url": "https://swissdevjobs.ch/jobs",
        "job_hints": ["/job", "/jobs/", "/position"],
        "wait_for": None,
    },
    "jobtic_ch": {
        "url": "https://www.jobtic.ch",
        "job_hints": ["/job", "/jobs/", "/position", "/offre", "/offer"],
        "wait_for": None,
    },
    "manfred": {
        "url": "https://www.getmanfred.com/ofertas-empleo",
        "job_hints": ["/job", "/oferta", "/empleo", "/position"],
        "wait_for": None,
    },
    "shakers": {
        "url": "https://www.shakers.com/en/jobs",
        "job_hints": ["/job", "/jobs/", "/project", "/position"],
        "wait_for": None,
    },
    "fourday_week": {
        "url": "https://4dayweek.io/remote-jobs",
        "job_hints": ["/job", "/jobs/", "/position", "/remote-jobs/"],
        "wait_for": None,
    },
    "joinup_ch": {
        "url": "https://www.joinup.ch/jobs",
        "job_hints": ["/job", "/jobs/", "/position", "/stelle"],
        "wait_for": None,
    },
}


def probe_source(name: str, cfg: dict) -> dict:
    url = cfg["url"]
    wait_for = cfg.get("wait_for")
    job_hints = cfg.get("job_hints", [])

    print(f"\n{'='*60}")
    print(f"  Probing: {name}")
    print(f"  URL: {url}")

    result = {
        "source": name,
        "url": url,
        "bytes": 0,
        "job_links": [],
        "ld_json_types": [],
        "next_data_keys": [],
        "apollo_state_keys": [],
        "candidate_selectors": [],
        "error": None,
    }

    try:
        html = fetch_rendered(url, wait_for=wait_for, timeout=25000)
    except BrowserNotAvailableError as e:
        result["error"] = str(e)
        print(f"  ERROR: {e}")
        return result
    except Exception as e:
        result["error"] = str(e)
        print(f"  ERROR: {e}")
        return result

    result["bytes"] = len(html)
    print(f"  Rendered: {len(html):,} bytes")

    soup = BeautifulSoup(html, "lxml")

    # ── Job-like links ─────────────────────────────────────────────────────
    links = [
        a["href"] for a in soup.find_all("a", href=True)
        if any(hint in a["href"] for hint in job_hints)
    ]
    result["job_links"] = links[:10]
    print(f"  Job-like links: {len(links)}")
    for lnk in links[:5]:
        print(f"    {lnk}")

    # ── Structured data (application/ld+json) ─────────────────────────────
    scripts = soup.find_all("script", type="application/ld+json")
    for s in scripts:
        try:
            data = json.loads(s.string or "{}")
            t = data.get("@type") or (data.get("@graph") or [{}])[0].get("@type")
            if t:
                result["ld_json_types"].append(t)
        except Exception:
            pass
    if result["ld_json_types"]:
        print(f"  LD+JSON types: {result['ld_json_types']}")

    # ── __NEXT_DATA__ ─────────────────────────────────────────────────────
    next_script = soup.find("script", id="__NEXT_DATA__")
    if next_script:
        try:
            nd = json.loads(next_script.string or "{}")
            result["next_data_keys"] = list(nd.get("props", {}).get("pageProps", {}).keys())[:10]
            print(f"  __NEXT_DATA__ pageProps keys: {result['next_data_keys']}")
        except Exception:
            result["next_data_keys"] = ["parse_error"]

    # ── Apollo state ──────────────────────────────────────────────────────
    for s in soup.find_all("script"):
        text = s.string or ""
        if "__APOLLO_STATE__" in text:
            m = re.search(r"__APOLLO_STATE__\s*=\s*(\{.{0,2000}})", text, re.DOTALL)
            if m:
                try:
                    ap = json.loads(m.group(1))
                    result["apollo_state_keys"] = list(ap.keys())[:10]
                    print(f"  __APOLLO_STATE__ keys: {result['apollo_state_keys']}")
                except Exception:
                    result["apollo_state_keys"] = ["parse_error"]

    # ── Candidate selectors (heuristic) ───────────────────────────────────
    candidates = []
    for tag in ["li", "div", "article", "section"]:
        for attr in ["data-testid", "class", "id"]:
            for el in soup.find_all(tag, **{attr: True})[:50]:
                val = el.get(attr, "")
                if isinstance(val, list):
                    val = " ".join(val)
                if any(w in val.lower() for w in ["job", "position", "card", "offer", "vacancy", "listing", "result"]):
                    sel = f"{tag}[{attr}~='{val.split()[0] if ' ' in val else val}']"
                    if sel not in candidates:
                        candidates.append(sel)
                    if len(candidates) >= 5:
                        break
            if len(candidates) >= 5:
                break

    result["candidate_selectors"] = candidates
    if candidates:
        print(f"  Candidate selectors: {candidates}")

    # ── First 500 chars of body text ──────────────────────────────────────
    body_text = soup.get_text(" ", strip=True)[:500]
    print(f"  Body text preview: {body_text[:200]!r}")

    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", help="Probe one source only")
    args = parser.parse_args()

    to_probe = {}
    if args.source:
        if args.source not in SOURCES:
            print(f"Unknown source: {args.source}. Available: {list(SOURCES)}")
            sys.exit(1)
        to_probe = {args.source: SOURCES[args.source]}
    else:
        to_probe = SOURCES

    results = []
    for name, cfg in to_probe.items():
        results.append(probe_source(name, cfg))

    # ── Save results ──────────────────────────────────────────────────────
    out = Path(__file__).parent / "probe_results.txt"
    with out.open("w", encoding="utf-8") as f:
        f.write("PROBE RESULTS\n" + "="*60 + "\n\n")
        for r in results:
            f.write(f"Source: {r['source']}\n")
            f.write(f"  URL: {r['url']}\n")
            f.write(f"  Bytes rendered: {r['bytes']:,}\n")
            f.write(f"  Job links ({len(r['job_links'])}): {r['job_links']}\n")
            f.write(f"  LD+JSON types: {r['ld_json_types']}\n")
            f.write(f"  __NEXT_DATA__ pageProps keys: {r['next_data_keys']}\n")
            f.write(f"  Apollo state keys: {r['apollo_state_keys']}\n")
            f.write(f"  Candidate selectors: {r['candidate_selectors']}\n")
            f.write(f"  Error: {r['error']}\n\n")

    print(f"\n{'='*60}")
    print(f"Results saved to: {out}")
    print("Share scripts/probe_results.txt to proceed with plugin builds.")


if __name__ == "__main__":
    main()
