"""apec_fr — APEC (Association Pour l'Emploi des Cadres), French executive job board.

The site's own search service: `POST https://www.apec.fr/cms/webservices/rechercheOffre` (JSON, no
browser), one search per profile keyword and per home-working option, 100 jobs per page
(`pagination.startIndex`), until `totalCount`. APEC's "Télétravail" filter (`typesTeletravail`) has
two options and no full-remote one: 20765 "Télétravail partiel possible", 20766 "Télétravail
ponctuel autorisé" (labels and counts read from the search page's filter panel). Jobs without either
are French on-site jobs, dropped by the keep filter, so they are not fetched.
Work mode: full remote when the title or ad snippet says so (`discovery/work_mode.py`), else hybrid
(tag "hybrid" + "télétravail partiel" / "télétravail ponctuel", "(hybrid)" after the location, kept).
The ad text is the service's `texteOffre` snippet; the ad page is not loaded (its data service
answers 403).
"""

import json
from datetime import date

import requests

from discovery.base import BaseSource
from discovery.dates import date_value
from discovery.work_mode import FULL_REMOTE_RE, REMOTE_TITLE_RE, keep_hybrid

SOURCE_NAME = "apec_fr"
SOURCE_TIER = "experimental"
MIN_EXPECTED_RESULTS = 1
NEEDS_BROWSER = False

_SEARCH_URL = "https://www.apec.fr/cms/webservices/rechercheOffre"
_OFFER_URL = "https://www.apec.fr/candidat/recherche-emploi.html/emploi/detail-offre/{num}"
_HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"),
    "Content-Type": "application/json",
    "Accept": "application/json",
    "Origin": "https://www.apec.fr",
    "Referer": "https://www.apec.fr/candidat/recherche-emploi.html/emploi",
}
_PAGE_SIZE = 100
_TELEWORK = {20765: "télétravail partiel", 20766: "télétravail ponctuel"}
_CONTRACT = {101888: "CDI", 101887: "CDD"}


class ApecFrSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        keywords = [k for k in (profile.get("keywords") or []) if k.strip()]
        records, seen, complete, enough = [], set(), True, False
        for kw in keywords:
            if enough:
                break
            for code, label in _TELEWORK.items():
                if enough:
                    break
                for page in range(self.max_pages):
                    body = {"motsCles": kw, "typesTeletravail": [code], "activeFiltre": True,
                            "pagination": {"range": _PAGE_SIZE, "startIndex": page * _PAGE_SIZE},
                            "sorts": [{"type": "SCORE", "direction": "DESCENDING"}]}
                    try:
                        resp = requests.post(_SEARCH_URL, headers=_HEADERS, data=json.dumps(body),
                                             timeout=self.timeout_api)
                        resp.raise_for_status()
                        data = resp.json()
                    except (requests.RequestException, ValueError) as exc:
                        print(f"  WARN [{SOURCE_NAME} {kw!r} {label} p{page}]: {exc} — keeping what was fetched, not cached")
                        complete = False
                        break
                    offers = data.get("resultats") or []
                    for offer in offers:
                        num = offer.get("numeroOffre")
                        if num and num not in seen:
                            seen.add(num)
                            records.append({**offer, "_telework": label})
                    enough = self.enough_jobs(records)
                    if enough or not offers or (page + 1) * _PAGE_SIZE >= (data.get("totalCount") or 0):
                        break

        if complete and records:
            self._save_cache(records)
        return records

    def _matches_profile(self, normalized: dict, profile: dict) -> bool:
        """Also keep hybrid jobs (partial home office): not remote, kept on purpose."""
        return super()._matches_profile(normalized, profile) or keep_hybrid(normalized, profile)

    def normalize(self, raw: dict) -> dict:
        title = raw.get("intitule") or ""
        snippet = raw.get("texteOffre") or ""
        remote = bool(REMOTE_TITLE_RE.search(title) or FULL_REMOTE_RE.search(title + " " + snippet))
        location = raw.get("lieuTexte") or "France"
        if not remote:
            location += " (hybrid)"
        salary_min, salary_max, salary_currency = self._parse_salary_range(raw.get("salaireTexte") or "")
        tags = ["remote" if remote else "hybrid", raw.get("_telework")]
        if _CONTRACT.get(raw.get("typeContrat")):
            tags.append(_CONTRACT[raw["typeContrat"]])
        num = raw.get("numeroOffre") or ""
        return {
            "source": SOURCE_NAME,
            "external_id": num,
            "title": title,
            "company_name": raw.get("nomCommercial") or "",
            "company_domain": None,
            "url": _OFFER_URL.format(num=num),
            "location": location,
            "remote": remote,
            "salary_min": salary_min,
            "salary_max": salary_max,
            "salary_currency": salary_currency,
            "posting_language": "fr",
            "date_posted": date_value(raw.get("datePublication")),
            "date_found": date.today().isoformat(),
            "tags": [t for t in tags if t],
            "description": self._clean_description(snippet) or None,
            "apply_url": None,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }
