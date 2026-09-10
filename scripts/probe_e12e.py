"""E12 probe E — collective_work and apec_fr card structure detail.
Temporary script — do not commit.
"""
import sys
sys.path.insert(0, "src")

from playwright.sync_api import sync_playwright
from bs4 import BeautifulSoup


def safe(s):
    return str(s).encode("ascii", "replace").decode("ascii")


def probe_collective(ctx):
    page = ctx.new_page()
    try:
        page.goto("https://www.collective.work/jobs/fr", wait_until="networkidle", timeout=30000)
        page.wait_for_timeout(6000)
        html = page.content()
        soup = BeautifulSoup(html, "lxml")

        # Find job links
        job_links = [a for a in soup.find_all("a", href=True)
                     if "/jobs/fr/" in a.get("href", "") and len(a["href"].split("/")) > 4]
        print(f"\n[collective_work] Job link count: {len(job_links)}")

        # Print first 3 cards' full HTML
        for i, a in enumerate(job_links[:3]):
            # Go up to find the container card
            card = a
            for _ in range(6):
                parent = card.parent
                if parent is None:
                    break
                card = parent
                if card.name in ("article", "section", "li") or (
                    card.get("class") and any(
                        x.lower() in " ".join(card.get("class", [])).lower()
                        for x in ["card", "job", "offer", "item", "result"]
                    )
                ):
                    break
            print(f"\n  Card {i+1} HTML (truncated):\n  {safe(str(card)[:600])}")

    finally:
        page.close()


def probe_apec(ctx):
    page = ctx.new_page()
    try:
        page.goto(
            "https://www.apec.fr/candidat/recherche-emploi.html/emploi?motsCles=product+manager&typeContrat=102888",
            wait_until="networkidle", timeout=30000)
        page.wait_for_timeout(5000)
        html = page.content()
        soup = BeautifulSoup(html, "lxml")

        # Job detail links
        job_links = [a for a in soup.find_all("a", href=True)
                     if "/detail-offre/" in a.get("href", "")]

        print(f"\n[apec_fr] Job links found: {len(job_links)}")

        # Get full text and structure of first 3 links
        for i, a in enumerate(job_links[:3]):
            href = a.get("href", "")
            texts = [t.strip() for t in a.stripped_strings]
            print(f"\n  Link {i+1}:")
            print(f"    href: {safe(href[:100])}")
            print(f"    texts: {[safe(t) for t in texts]}")

            # Go up to the card container
            card = a.parent
            for _ in range(5):
                if card.name in ("li", "article"):
                    break
                if card.parent:
                    card = card.parent
            print(f"    Card texts: {[safe(t[:60]) for t in card.stripped_strings][:10]}")

        # Pagination check
        pagination = soup.find_all(attrs={"class": lambda c: c and "pagination" in " ".join(c).lower()})
        print(f"\n  Pagination elements: {len(pagination)}")
        # Look for 'page' parameter in links
        page_links = [a.get("href","") for a in soup.find_all("a", href=True) if "&page=" in a.get("href","")]
        print(f"  Page links: {page_links[:5]}")
    finally:
        page.close()


with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    ctx = browser.new_context(
        user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36",
        viewport={"width": 1280, "height": 900},
    )
    probe_collective(ctx)
    probe_apec(ctx)
    browser.close()
    print("\nProbe E complete.")
