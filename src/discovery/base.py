import hashlib
import json
import re
import sys
from abc import ABC, abstractmethod
from datetime import date, datetime, timedelta
from pathlib import Path


class BaseSource(ABC):
    SOURCE_NAME: str = ""
    SOURCE_TIER: str = "best_effort"
    MIN_EXPECTED_RESULTS: int = 1
    NEEDS_BROWSER: bool = False

    def __init__(self, config: dict):
        self.config = config
        net = config.get("network", {})
        self.cache_dir = Path(config.get("cache_dir", "cache/passive"))
        self.timeout_api = net.get("timeout_api", 10)
        self.timeout_scraper = net.get("timeout_scraper", 15)
        # Safety ceiling, not a target: paginating sources stop earlier on an empty page.
        # It exists because some sites ignore the page number and keep serving page 1.
        self.max_pages = net.get("max_pages_per_source", 20)
        self._description_cache: dict[str, str | None] = {}

    @abstractmethod
    def fetch(self, profile: dict) -> list[dict]:
        """Fetch raw records from the source. Must call _save_cache() before returning."""
        ...

    @abstractmethod
    def normalize(self, raw: dict) -> dict:
        """Normalize one raw record to Scout's job schema.

        Required fields: source, external_id, title, company_name, company_domain,
        url, location, remote, salary_min, salary_max, salary_currency,
        posting_language, date_posted, date_found, tags, description, raw_data.

        `description` — full plain-text job posting body. Populated for every record,
        every source, no exceptions: extract it from the raw payload if present there,
        otherwise fetch it from the job's own detail page/endpoint before returning.
        `null` only if the detail fetch itself fails (soft-fail per source rules).

        Contact fields (null when not provided by source):
          apply_url     — direct application form URL (distinct from job posting url)
          contact_email — recruiter / HR inbox / ATS mailbox email
          contact_name  — recruiter or hiring manager name
          contact_phone — phone number
        """
        ...

    def run(self, profile: dict) -> list[dict]:
        """Fetch → normalize → keep-filter → dedup-hash. Returns ready-to-write records."""
        raw_records = self.fetch(profile)
        results = []
        for raw in raw_records:
            normalized = self.normalize(raw)
            if not normalized.get("title"):
                continue
            if normalized.get("tags"):
                seen_tags = set()
                deduped = []
                for t in normalized["tags"]:
                    key_t = t.strip().lower() if isinstance(t, str) else t
                    if key_t and key_t not in seen_tags:
                        seen_tags.add(key_t)
                        deduped.append(t)
                normalized["tags"] = deduped
            if not self._matches_profile(normalized, profile):
                continue
            key = normalized.get("company_domain") or self._norm(normalized.get("company_name", ""))
            normalized["dedup_hash"] = self.compute_dedup_hash(
                normalized["title"], key, normalized.get("external_id", "")
            )
            results.append(normalized)
        return results

    # ── source name resolution ────────────────────────────────────────────────

    def _src_name(self) -> str:
        """Get SOURCE_NAME from the concrete plugin module.

        Plugins define SOURCE_NAME at module level (not as a class attribute),
        so self.SOURCE_NAME always resolves to BaseSource.SOURCE_NAME = "".
        This method looks it up from the plugin's own module instead.
        """
        cls_val = type(self).__dict__.get("SOURCE_NAME")
        if cls_val:
            return cls_val
        mod = sys.modules.get(type(self).__module__)
        return (getattr(mod, "SOURCE_NAME", "") or "").strip() or type(self).__name__.lower()

    # ── dedup hash ────────────────────────────────────────────────────────────

    def compute_dedup_hash(self, title: str, key: str, external_id: str = "") -> str:
        payload = f"{self._norm(title)}|{self._norm(key)}"
        if external_id:
            payload += f"|{self._src_name()}:{external_id}"
        return hashlib.sha256(payload.encode()).hexdigest()

    # ── cache ─────────────────────────────────────────────────────────────────

    def _cache_path(self) -> Path:
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        return self.cache_dir / f"{self._src_name()}_{date.today().isoformat()}.json"

    def _load_cache(self) -> list[dict] | None:
        path = self._cache_path()
        if not path.exists():
            return None
        age = datetime.now() - datetime.fromtimestamp(path.stat().st_mtime)
        if age > timedelta(hours=24):
            return None
        with path.open(encoding="utf-8") as f:
            return json.load(f)

    def _save_cache(self, records: list[dict]) -> None:
        if not records:
            return
        with self._cache_path().open("w", encoding="utf-8") as f:
            json.dump(records, f, ensure_ascii=False, default=str)

    # ── helpers ───────────────────────────────────────────────────────────────

    @staticmethod
    def _clean_description(html_or_text: str) -> str | None:
        """Strip HTML/markup down to plain text for the `description` field.

        Some sources (e.g. greenhouse's `content=true`) return HTML that has
        already been entity-escaped once (literal "&lt;div&gt;..." in the JSON
        string) — unescape first so tag-stripping actually sees real tags.
        """
        if not html_or_text:
            return None
        import html as _html
        text = _html.unescape(html_or_text)
        if "<" in text and ">" in text:
            try:
                from bs4 import BeautifulSoup
                text = BeautifulSoup(text, "lxml").get_text(separator="\n")
            except Exception:
                text = re.sub(r"<[^>]+>", " ", text)
        text = text.replace("\r\n", "\n")
        text = re.sub(r"[ \t]+", " ", text)
        text = re.sub(r"\n\s*\n+", "\n\n", text)
        text = text.strip()
        return text or None

    def _fetch_description(self, url: str, selector: str | None = None) -> str | None:
        """Fetch a job's own detail page and pull the description text out of it.

        Generic fallback for scrapers whose listing page has no description.
        `selector` is a CSS selector for the description container; if omitted,
        tries a list of common content-container selectors before giving up.
        """
        if not url:
            return None
        # A site that repeats the same jobs across pages must not cost a detail request per repeat.
        if url in self._description_cache:
            return self._description_cache[url]
        text = self._fetch_description_uncached(url, selector)
        self._description_cache[url] = text
        return text

    def _fetch_description_uncached(self, url: str, selector: str | None = None) -> str | None:
        try:
            import requests
            from bs4 import BeautifulSoup

            resp = requests.get(
                url,
                headers={"User-Agent": "scout-job-tool/1.0"},
                timeout=self.timeout_scraper,
            )
            resp.raise_for_status()
            soup = BeautifulSoup(resp.text, "lxml")
            for tag in soup.select("nav, header, footer, script, style"):
                tag.decompose()

            candidates = [selector] if selector else []
            candidates += [
                "[class*='description' i]",
                "[class*='job-description' i]",
                "[id*='description' i]",
                "article",
                "main",
            ]
            for sel in candidates:
                if not sel:
                    continue
                node = soup.select_one(sel)
                if node:
                    text = self._clean_description(str(node))
                    if text and len(text) > 40:
                        return text
            # No matching container — page likely renders the description client-side
            # (JS/React). Returning None here is correct: a full-body dump at this
            # point is just site chrome (nav/menus), not the actual job text.
            return None
        except Exception as exc:
            print(f"  WARN [{self._src_name()}] description fetch failed for {url}: {exc}")
            return None

    _CURRENCY_SYMBOLS = {"$": "USD", "€": "EUR", "£": "GBP", "¥": "JPY", "₹": "INR"}

    @classmethod
    def _parse_salary_range(cls, text: str) -> tuple[int | None, int | None, str | None]:
        """Extract (min, max, currency) from a free-text salary string.

        Handles: "$70,000 - $90,000", "€40K-€60K", "£50,000/year", "90000 EUR",
        "100.000 - 120.000 €" (EU), "CHF 90'000 - 125'000" (CH), "50 000 - 75 000 €" (FR,
        plain or narrow-no-break space as thousands separator).
        Returns (None, None, None) if nothing parseable — never guess.
        """
        if not text or not isinstance(text, str):
            return None, None, None

        currency = None
        for symbol, code in cls._CURRENCY_SYMBOLS.items():
            if symbol in text:
                currency = code
                break
        if currency is None:
            m = re.search(r"\b(USD|EUR|GBP|CHF|CAD|BRL|INR)\b", text, re.I)
            if m:
                currency = m.group(1).upper()

        sep = "   .,'"  # space, NBSP, narrow-no-break space, dot, comma, apostrophe
        numbers = []
        for m in re.finditer(r"(\d(?:[\d" + sep + r"]*\d)?)\s*([kK])?", text):
            raw_num, k_suffix = m.group(1), m.group(2)
            if re.fullmatch(r"\d{1,3}([" + sep + r"]\d{3})+", raw_num):
                # Thousands-grouped number: "100.000" (EU), "90'000" (CH), "70,000"
                # (US), "50 000" (FR) — strip the separator rather than reading it
                # as a decimal point ("100.000" is not "one hundred point zero zero zero").
                raw_num = re.sub(r"[" + sep + r"]", "", raw_num)
            else:
                raw_num = raw_num.replace(",", "").replace("'", "").rstrip(".")
            if not raw_num:
                continue
            try:
                value = float(raw_num)
            except ValueError:
                continue
            if k_suffix:
                value *= 1000
            numbers.append(int(value))

        if not numbers:
            return None, None, currency
        if len(numbers) == 1:
            return numbers[0], numbers[0], currency
        return min(numbers), max(numbers), currency
    @staticmethod
    def _norm(text: str) -> str:
        """Lowercase, strip punctuation, collapse whitespace."""
        text = (text or "").lower()
        text = re.sub(r"[^\w\s]", "", text)
        text = re.sub(r"\s+", " ", text).strip()
        return text

    def _detect_language(self, text: str) -> str:
        text_lower = (text or "").lower()
        fr_hits = sum(1 for w in ["emploi", "poste", "recherche", "entreprise", "équipe", "stage"] if w in text_lower)
        es_hits = sum(1 for w in ["empleo", "puesto", "empresa", "equipo", "trabajo", "búsqueda"] if w in text_lower)
        if fr_hits > es_hits and fr_hits >= 2:
            return "fr"
        if es_hits > fr_hits and es_hits >= 2:
            return "es"
        return "en"

    def _matches_profile(self, normalized: dict, profile: dict) -> bool:
        """Keep filter: keep if remote=True OR location matches a profile locations entry."""
        if normalized.get("remote"):
            return True
        location = (normalized.get("location") or "").lower()
        for loc in profile.get("locations", []):
            if loc.lower() in location or location in loc.lower():
                return True
        return False
