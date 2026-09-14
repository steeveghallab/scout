"""E12 probe D — jobrapido card structure + ageelink/collective detail.
Temporary script — do not commit.
"""
import sys
sys.path.insert(0, "src")

from playwright.sync_api import sync_playwright
from bs4 import BeautifulSoup


def safe(s):
    return str(s).encode("ascii", "replace").decode("ascii")


def probe_jobrapido(ctx):
    page = ctx.new_page()
    try:
        page.goto("https://fr.jobrapido.com/Offres-d-emploi-pour-Product-Manager?w=France",
                  wait_until="networkidle", timeout=30000)
        page.wait_for_timeout(5000)
        html = page.content()
        soup = BeautifulSoup(html, "lxml")

        # Look at all anchor tags with any href that doesn't look like navigation
        all_a = soup.find_all("a", href=True)
        print(f"\n[jobrapido_fr] Total <a> tags: {len(all_a)}")
        print("  All unique href patterns:")
        seen = set()
        for a in all_a:
            href = a.get("href", "")
            # Collapse to pattern
            import re
            pattern = re.sub(r'\d+', 'N', href)[:80]
            if pattern not in seen:
                seen.add(pattern)
                print(f"    {safe(href[:80])}")

        # Look for any data attributes suggesting job IDs
        elements_with_data = soup.find_all(attrs={"data-jobid": True})
        elements_with_data2 = soup.find_all(attrs={"data-id": True})
        print(f"\n  data-jobid elements: {len(elements_with_data)}")
        print(f"  data-id elements: {len(elements_with_data2)}")
        if elements_with_data:
            print(f"  Sample data-jobid: {safe(str(elements_with_data[0])[:200])}")
        if elements_with_data2:
            print(f"  Sample data-id: {safe(str(elements_with_data2[0])[:200])}")

        # Div/article card structure
        divs_with_class = [d for d in soup.find_all("div") if d.get("class") and
                           any("job" in c.lower() or "result" in c.lower() or "card" in c.lower()
                               for c in d.get("class", []))]
        print(f"\n  Div cards (job/result/card class): {len(divs_with_class)}")
        if divs_with_class:
            print(f"  First card HTML: {safe(str(divs_with_class[0])[:400])}")

    finally:
        page.close()


def probe_ageelink_cards(ctx):
    page = ctx.new_page()
    try:
        page.goto("https://www.ageelink.com/offres-emploi/",
                  wait_until="networkidle", timeout=30000)
        page.wait_for_timeout(5000)
        html = page.content()
        soup = BeautifulSoup(html, "lxml")

        # Find all individual job links
        job_links = [(a.get("href", ""), a.get_text(strip=True))
                     for a in soup.find_all("a", href=True)
                     if "/offres-emploi/job/" in a.get("href", "")]
        print(f"\n[ageelink] Individual job links: {len(job_links)}")
        for href, txt in job_links[:15]:
            print(f"  {safe(href)} | {safe(txt)}")

        # Check total job count in body
        body = soup.get_text(" ", strip=True)
        import re
        count_m = re.search(r"(\d+)\s+Offres?\s+d.emploi", body, re.I)
        print(f"  Job count in body: {count_m.group(0) if count_m else 'not found'}")
        print(f"  Body[400:700]: {safe(body[400:700])!r}")
    finally:
        page.close()


def probe_collective_pm(ctx):
    page = ctx.new_page()
    try:
        page.goto("https://www.collective.work/jobs/fr",
                  wait_until="networkidle", timeout=30000)
        page.wait_for_timeout(6000)
        html = page.content()
        soup = BeautifulSoup(html, "lxml")

        # Find all individual job links
        job_links = [(a.get("href", ""), a.get_text(strip=True)[:80])
                     for a in soup.find_all("a", href=True)
                     if "/jobs/fr/" in a.get("href", "") and
                     len(a.get("href", "").split("/")) > 3]
        print(f"\n[collective_work] Individual job links: {len(job_links)}")
        for href, txt in job_links[:15]:
            print(f"  {safe(href[-60:])} | {safe(txt)}")

        # Check what HTML structure the job cards have
        body = soup.get_text(" ", strip=True)
        print(f"  Body[350:700]: {safe(body[350:700])!r}")
    finally:
        page.close()


def probe_apec_cards(ctx):
    page = ctx.new_page()
    try:
        page.goto(
            "https://www.apec.fr/candidat/recherche-emploi.html/emploi?motsCles=product+manager&typeContrat=102888",
            wait_until="networkidle", timeout=30000)
        page.wait_for_timeout(5000)
        html = page.content()
        soup = BeautifulSoup(html, "lxml")

        # Find all job detail links
        job_links = [(a.get("href", ""), a.get_text(strip=True)[:80])
                     for a in soup.find_all("a", href=True)
                     if "/detail-offre/" in a.get("href", "")]
        print(f"\n[apec_fr] Job detail links: {len(job_links)}")
        for href, txt in job_links[:10]:
            print(f"  {safe(href[:80])} | {safe(txt)}")

        # Check card structure — what wraps each job
        import re
        # Look for the job list container
        containers = soup.find_all(attrs={"class": re.compile(r"result|job.*list|offer|annonce", re.I)})
        print(f"  Container candidates: {len(containers)}")
        if containers:
            print(f"  First container: {safe(str(containers[0])[:300])}")

        # Data attributes
        data_ids = soup.find_all(attrs={"id": re.compile(r"\d{8,}W")})
        print(f"  Elements with offer ID attr: {len(data_ids)}")
        if data_ids:
            print(f"  Sample: {safe(str(data_ids[0])[:300])}")
    finally:
        page.close()


with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    ctx = browser.new_context(
        user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36",
        viewport={"width": 1280, "height": 900},
    )
    probe_jobrapido(ctx)
    probe_ageelink_cards(ctx)
    probe_collective_pm(ctx)
    probe_apec_cards(ctx)
    browser.close()
    print("\nProbe D complete.")
