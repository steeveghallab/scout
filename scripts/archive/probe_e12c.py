"""E12 probe C — targeted HTML structure check for borderline sources.
Temporary script — do not commit.
"""
import sys
sys.path.insert(0, "src")

from playwright.sync_api import sync_playwright
from bs4 import BeautifulSoup

CONSENT_SELS = [
    "#didomi-notice-agree-button", "#onetrust-accept-btn-handler",
    ".onetrust-accept-btn-handler", "#CybotCookiebotDialogBodyButtonAccept",
    "#CybotCookiebotDialogBodyLevelButtonLevelOptinAllowAll",
    "button[id*='accept']", "button[class*='accept']",
]


def safe(s):
    if isinstance(s, bytes):
        return s.decode("ascii", "replace")
    return str(s).encode("ascii", "replace").decode("ascii")


def probe(browser, name, url, wait_sel=None, extra_wait=5000):
    page = browser.new_page()
    try:
        try:
            page.goto(url, wait_until="networkidle", timeout=30000)
        except Exception as e:
            print(f"\n[{name}] NAV ERROR: {safe(str(e)[:120])}")
            return

        for sel in CONSENT_SELS:
            try:
                page.wait_for_selector(sel, timeout=2000)
                page.evaluate(f"document.querySelector({sel!r})?.click()")
                page.wait_for_timeout(2000)
                break
            except Exception:
                continue

        page.wait_for_timeout(extra_wait)
        if wait_sel:
            try:
                page.wait_for_selector(wait_sel, timeout=10000)
            except Exception:
                pass

        html = page.content()
        soup = BeautifulSoup(html, "lxml")

        # Inspect link structure for job-looking hrefs
        all_links = [(a.get("href", ""), a.get_text(strip=True)[:60])
                     for a in soup.find_all("a", href=True)]

        # Find likely job links — more inclusive patterns
        job_links = [
            (href, txt) for href, txt in all_links
            if any(kw in href.lower() for kw in [
                "/job", "/offre", "/empleo", "/emploi", "/offer", "/position",
                "/missions", "/annonce", "/vacancy", "/detail-offre", "product-manager",
                "product+manager", "chef-de-produit", "offres-d-emploi",
            ])
        ]

        # Get all tag counts for the page
        cards = soup.find_all("article") + soup.find_all(class_=lambda c: c and any(
            x in c for x in ["card", "Card", "job", "Job", "offre", "Offre", "result", "listing"]
        ) if c else [])

        body = soup.get_text(" ", strip=True)

        print(f"\n{'='*60}")
        print(f"[{name}]  URL: {safe(page.url)}")
        print(f"  All job-like links ({len(job_links)}):")
        for href, txt in job_links[:10]:
            print(f"    {safe(href)[:80]}  |  {safe(txt)[:40]}")
        print(f"  Card-like elements: {len(cards)}")
        print(f"  Body[0:400]: {safe(body[:400])!r}")
    finally:
        page.close()


with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    ctx = browser.new_context(
        user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36",
        viewport={"width": 1280, "height": 900},
    )

    probe(ctx, "apec_fr",
          "https://www.apec.fr/candidat/recherche-emploi.html/emploi?motsCles=product+manager&typeContrat=102888")

    probe(ctx, "cadremploi",
          "https://www.cadremploi.fr/emploi/liste_offres?intitule=product+manager&teletr=true",
          extra_wait=6000)

    probe(ctx, "cadremploi_detail",
          "https://www.cadremploi.fr/emploi/liste_offres?intitule=product+manager&page=1&teletr=true",
          extra_wait=6000)

    probe(ctx, "chooseyourboss",
          "https://www.chooseyourboss.com/offres/recherche?q=product+manager&contract=cdi",
          extra_wait=5000)

    probe(ctx, "jobijoba_fr_wait",
          "https://www.jobijoba.com/fr/jobs/?q=product+manager&remote=true",
          extra_wait=8000)

    probe(ctx, "jobrapido_fr_detail",
          "https://fr.jobrapido.com/Offres-d-emploi-pour-Product-Manager?w=France",
          extra_wait=5000)

    probe(ctx, "collective_work_pm",
          "https://www.collective.work/jobs/fr",
          extra_wait=6000)

    probe(ctx, "ageelink_detail",
          "https://www.ageelink.com/offres-emploi/",
          extra_wait=6000)

    probe(ctx, "meteojob_retry",
          "https://www.meteojob.com/jobsearch/offres?q=product+manager&l=teletravail",
          extra_wait=8000)

    browser.close()
    print("\n\nProbe C complete.")
