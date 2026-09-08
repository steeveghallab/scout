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
        self.max_pages = net.get("max_pages_per_source", 5)

    @abstractmethod
    def fetch(self, profile: dict) -> list[dict]:
        """Fetch raw records from the source. Must call _save_cache() before returning."""
        ...

    @abstractmethod
    def normalize(self, raw: dict) -> dict:
        """Normalize one raw record to Scout's job schema.

        Required fields: source, external_id, title, company_name, company_domain,
        url, location, remote, salary_min, salary_max, salary_currency,
        posting_language, date_posted, date_found, tags, raw_data.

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
    def _norm(text: str) -> str:
        """Lowercase, strip punctuation, collapse whitespace, strip trailing city suffix."""
        text = (text or "").lower()
        text = re.sub(r"[^\w\s]", "", text)
        text = re.sub(r"\s+", " ", text).strip()
        text = re.sub(r"[\-,]\s*[a-z\s]+$", "", text).strip()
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
