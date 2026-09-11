"""France Travail — France's largest job board. OAuth2 client credentials.

Register at https://francetravail.io/partenaires to get client_id + client_secret.
Set france_travail.client_id and france_travail.client_secret in config.yaml.

Rate limits: governed by the OAuth token (1500s TTL). The search endpoint uses
Content-Range header pagination — max 150 results per request.
"""

import requests
from datetime import date

from discovery.base import BaseSource

SOURCE_NAME = "france_travail"
SOURCE_TIER = "core"
MIN_EXPECTED_RESULTS = 5
NEEDS_BROWSER = False

_TOKEN_URL = "https://entreprise.francetravail.fr/connexion/oauth2/access_token?realm=%2Fpartenaire"
_SEARCH_URL = "https://api.francetravail.io/partenaire/offresdemploi/v2/offres/search"
_SCOPE = "api_offresdemploiv2 o2dsoffre"
_PAGE_SIZE = 150  # max allowed by the API


class FranceTravailSource(BaseSource):

    def _get_token(self, client_id: str, client_secret: str) -> str:
        resp = requests.post(
            _TOKEN_URL,
            data={
                "grant_type": "client_credentials",
                "client_id": client_id,
                "client_secret": client_secret,
                "scope": _SCOPE,
            },
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            timeout=self.timeout_api,
            verify=False,
        )
        resp.raise_for_status()
        return resp.json()["access_token"]

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        client_id = self.config.get("france_travail", {}).get("client_id", "")
        client_secret = self.config.get("france_travail", {}).get("client_secret", "")
        if not client_id or not client_secret:
            print("  SKIPPED [france_travail]: no client_id/client_secret — register at francetravail.io/partenaires")
            return []

        token = self._get_token(client_id, client_secret)
        headers = {
            "Authorization": f"Bearer {token}",
            "Accept": "application/json",
        }
        keywords = " ".join((profile.get("keywords") or [])[:3])
        records: list[dict] = []

        for page in range(self.max_pages):
            start = page * _PAGE_SIZE
            end = start + _PAGE_SIZE - 1
            resp = requests.get(
                _SEARCH_URL,
                params={
                    "motsCles": keywords,
                    "sort": 1,  # by date desc
                },
                headers={**headers, "Range": f"items={start}-{end}"},
                timeout=self.timeout_api,
                verify=False,
            )
            if resp.status_code == 204:
                # no content — no more results
                break
            resp.raise_for_status()
            batch = resp.json()
            if not batch:
                break
            records.extend(batch)
            # Content-Range: items 0-149/3456
            content_range = resp.headers.get("Content-Range", "")
            if content_range:
                try:
                    total = int(content_range.split("/")[-1])
                    if start + _PAGE_SIZE >= total:
                        break
                except ValueError:
                    break
            if len(batch) < _PAGE_SIZE:
                break

        self._save_cache(records)
        return records

    def normalize(self, raw: dict) -> dict:
        entreprise = raw.get("entreprise") or {}
        lieu = raw.get("lieuTravail") or {}
        salaire = raw.get("salaire") or {}
        origine = raw.get("origineOffre") or {}

        location_str = lieu.get("libelle", "")
        is_remote = (
            raw.get("typeContrat", "") in ("TEL",)
            or "télétravail" in (raw.get("description") or "").lower()
            or "remote" in (raw.get("description") or "").lower()
        )

        # salary: France Travail provides a text label, not structured min/max
        salary_label = salaire.get("libelle", "")
        salary_min = salaire.get("min")
        salary_max = salaire.get("max")
        try:
            salary_min = float(salary_min) if salary_min is not None else None
            salary_max = float(salary_max) if salary_max is not None else None
        except (ValueError, TypeError):
            salary_min = salary_max = None

        url = origine.get("urlOrigine") or f"https://candidat.francetravail.fr/offres/recherche/detail/{raw.get('id', '')}"
        date_posted = (raw.get("dateCreation") or "")[:10] or None
        contact = raw.get("contact") or {}
        tags = [raw.get("typeContratLibelle", "")] if raw.get("typeContratLibelle") else []
        tags += [c.get("libelle", "") for c in (raw.get("competences") or []) if c.get("libelle")]

        return {
            "source": SOURCE_NAME,
            "external_id": raw.get("id", ""),
            "title": raw.get("intitule", ""),
            "company_name": entreprise.get("nom", ""),
            "company_domain": None,
            "url": url,
            "location": location_str,
            "remote": is_remote,
            "salary_min": salary_min,
            "salary_max": salary_max,
            "salary_currency": "EUR" if (salary_min or salary_max or salary_label) else None,
            "posting_language": "fr",  # France Travail is always French
            "date_posted": date_posted,
            "date_found": date.today().isoformat(),
            "tags": tags,
            "description": self._clean_description(raw.get("description", "")),
            "apply_url": origine.get("urlOrigine"),
            "contact_email": contact.get("courriel"),
            "contact_name": contact.get("nom"),
            "contact_phone": contact.get("telephone") or contact.get("coordonnees1"),
            "raw_data": raw,
        }
