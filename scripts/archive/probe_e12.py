"""E12 probe script — check if job cards render via Playwright for 15 sources.
Temporary script — do not commit.
"""
import sys
sys.path.insert(0, "src")

from playwright.sync_api import sync_playwright
from bs4 import BeautifulSoup

SOURCES = {
    "apec_fr":         "https://www.apec.fr/candidat/recherche-emploi.html/emploi?motsCles=product+manager&typeContrat=102888",
    "cadremploi":      "https://www.cadremploi.fr/emploi/liste_offres?intitule=product+manager&teletr=true",
    "hellowork":       "https://www.hellowork.com/fr-fr/emplois/recherche.html?k=product+manager&c=8",
    "lesjeudis":       "https://www.lesjeudis.com/emplois?query=product+manager",
    "meteojob":        "https://www.meteojob.com/jobsearch/offres?q=product+manager&l=teletravail",
    "regionsjob":      "https://www.regionsjob.com/toutes-les-offres-emploi/product+manager.html",
    "chooseyourboss":  "https://www.chooseyourboss.com/offres/recherche?q=product+manager",
    "jobijoba_fr":     "https://www.jobijoba.com/fr/jobs/?q=product+manager&remote=true",
    "jobrapido_fr":    "https://fr.jobrapido.com/jobsearch?q=product+manager&w=France",
    "lennys_jobs":     "https://jobs.lennysnewsletter.com/jobs",
    "collective_work": "https://www.collective.work/jobs",
    "scrum_league":    "https://scrum.org/resources/jobs",
    "frenchproduit":   "https://www.frenchproduit.com/jobs",
    "women_in_product":"https://www.womenin.co/product-management-jobs",
    "ageelink":        "https://www.ageelink.com/offres-emploi/",
}

CONSENT_SELS = [
    "#didomi-notice-agree-button",
    "#onetrust-accept-btn-handler",
    ".onetrust-accept-btn-handler",
    "#CybotCookiebotDialogBodyButtonAccept",
    "#CybotCookiebotDialogBodyLevelButtonLevelOptinAllowAll",
    "button[id*='accept']",
    "button[class*='accept']",
]

JOB_HREF_KEYWORDS = [
    "/job", "/offre", "/empleo", "/emploi", "/offer", "/position",
    "/missions", "/annonce", "/vacancy",
]


def probe_source(page, name, url):
    try:
        page.goto(url, wait_until="networkidle", timeout=25000)
    except Exception as e:
        print(f"\n[{name}] NAVIGATION ERROR: {e}")
        return

    # Try consent buttons
    for sel in CONSENT_SELS:
        try:
            page.wait_for_selector(sel, timeout=2000)
            page.evaluate(f"document.querySelector({sel!r})?.click()")
            page.wait_for_timeout(2000)
            break
        except Exception:
            continue

    page.wait_for_timeout(4000)

    html = page.content()
    soup = BeautifulSoup(html, "lxml")

    job_links = [
        a.get("href", "")
        for a in soup.find_all("a", href=True)
        if any(kw in a.get("href", "").lower() for kw in JOB_HREF_KEYWORDS)
    ]
    articles = soup.find_all("article")
    body_text = soup.get_text(" ", strip=True)

    # Check for login walls / CAPTCHA signals
    login_signals = any(x in body_text.lower() for x in [
        "se connecter", "connexion", "login", "sign in", "créer un compte",
        "captcha", "robot", "verify you are human",
    ])

    safe_body = body_text[:250].encode("ascii", "replace").decode("ascii")
    safe_links = [lnk.encode("ascii", "replace").decode("ascii") for lnk in job_links[:5]]
    print(f"\n[{name}]")
    print(f"  Final URL: {page.url}")
    print(f"  Job links: {len(job_links)},  articles: {len(articles)}")
    print(f"  Sample links: {safe_links}")
    print(f"  Login/CAPTCHA signals: {login_signals}")
    print(f"  Body snippet: {safe_body!r}")


with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    ctx = browser.new_context(
        user_agent=(
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/120.0.0.0 Safari/537.36"
        ),
        viewport={"width": 1280, "height": 900},
    )
    page = ctx.new_page()

    for name, url in SOURCES.items():
        probe_source(page, name, url)

    browser.close()
    print("\n\nProbe complete.")
