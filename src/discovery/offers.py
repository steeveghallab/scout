"""
src/discovery/offers.py — one job per offer in a profile's jobs_master.json. A record is one source's sighting of
an offer (its key: record_key); the records of the same offer are one job (one_job_per_offer): its own record with
"sources" (every source that found it) and "also_found" (the other records, whole).
"""

import difflib
import hashlib
import re
from collections import defaultdict

from discovery.places import has_place, place_countries, same_place, says_remote
from discovery.work_mode import HYBRID_PLACE

# A legal form at the end of a company name, after a space, a dot or a comma ("pubGENIUS.inc", "Acme S.L.")
LEGAL_FORM = re.compile(r"(?<=\w)[\s.,]+(?:inc|llc|ltd|gmbh|s\.?\s?a\.?\s?s|s\.?\s?l|s\.?\s?a|b\.?\s?v)\.?$")

# Two ad texts this alike (share of their words, in order) are one ad, put online again or copied by another source.
SAME_TEXT = 0.9


def norm(text: str) -> str:
    """Lowercase, strip punctuation, collapse whitespace."""
    text = (text or "").lower()
    text = re.sub(r"[^\w\s]", "", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def company(name: str) -> str:
    """A company name as offers compare it: norm of it without its legal form (LEGAL_FORM)."""
    return norm(LEGAL_FORM.sub("", (name or "").strip().lower()))


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def dedup_hash(title: str, key: str, source: str, external_id: str = "") -> str:
    """A job's dedup_hash from its title, its company (key: domain, else name) and the source's own id of it."""
    return _sha(f"{norm(title)}|{norm(key)}" + (f"|{source}:{external_id}" if external_id else ""))


def profile_hash(job_hash: str, profile: str) -> str:
    """job_hash made the profile's own: two people track the same posting apart."""
    return _sha(f"{job_hash}|profile:{profile}")


def place_hash(job_hash: str | None, place: str | None) -> str | None:
    """job_hash made apart for the job in `place`: Turso stores it as a row of its own."""
    return job_hash and _sha(f"{job_hash}|place:{norm(place)}")


def hash_made_again(old: dict, new: dict) -> str | None:
    """The dedup_hash of a saved job whose title or company name changed from old's to new's, made the way old's was
    (of any of its sources, its profile's own or not, apart for its place or not); None when old's is not found so."""
    places = {old.get("location"), (old.get("location") or "").removesuffix(HYBRID_PLACE)}
    of_profile = [lambda h: h, lambda h: profile_hash(h, old.get("profile"))]
    of_place = [lambda h: h, *(lambda h, p=p: place_hash(h, p) for p in places)]
    for source in (old.get("source") or "").split(", "):
        def first(job):
            return dedup_hash(job["title"], old.get("company_domain") or job["company_name"], source,
                              old.get("external_id") or "")
        for profiled in of_profile:
            for placed in of_place:
                if placed(profiled(first(old))) == old["dedup_hash"]:
                    return placed(profiled(first(new)))
    return None


def record_key(record: dict) -> tuple:
    """A record's key: its source and the source's own id of the offer."""
    return record.get("source"), record.get("external_id")


def records_of(job: dict) -> list[dict]:
    """The records a job of jobs_master.json holds: its own, then each other source's (also_found)."""
    own = {k: v for k, v in job.items() if k not in ("sources", "also_found")}
    return [own, *(job.get("also_found") or [])]


def places_fit(a: dict, b: dict) -> bool:
    """True when the two records' locations are one place: never when both name countries (place_countries) and
    share none ("Remote, Canada" and "Remote, Germany"); else when one says remote (says_remote: "Remote" and
    "Barcelona"), when both name places and one of each is the same (same_place: "Barcelona" and "Catalonia", not
    "Barcelona" and "Galicia"), or when neither names a place (has_place: "Spain" and "Spain"). A place and a
    country only ("Barcelona" and "Spain") are two."""
    loc_a, loc_b = a.get("location"), b.get("location")
    countries_a, countries_b = place_countries(loc_a), place_countries(loc_b)
    if countries_a and countries_b and not countries_a & countries_b:
        return False
    if says_remote(loc_a) or says_remote(loc_b):
        return True
    same = same_place(loc_a, loc_b)
    return same if same is not None else not (has_place(loc_a) or has_place(loc_b))


def sighting_of(record: dict, records: list[dict]) -> dict | None:
    """The record of `records` that `record` is a later sighting of: the same record_key and the same place (the same
    location text first, else places_fit); None when there is none (the same key in another place is another job)."""
    same_key = [r for r in records if record_key(r) == record_key(record)]
    return next((r for r in same_key if r.get("location") == record.get("location")), None) or next(
        (r for r in same_key if places_fit(r, record)), None)


def _same_text(a: dict, b: dict) -> bool:
    """True when both records have an ad text and they are at least SAME_TEXT alike (norm's words, in order)."""
    words_a, words_b = norm(a.get("description")).split(), norm(b.get("description")).split()
    return bool(words_a and words_b) and difflib.SequenceMatcher(None, words_a, words_b, autojunk=False).ratio() >= SAME_TEXT


def latest_date(dates) -> str | None:
    """The latest of publication dates (compared by day); None when there is none."""
    return max((d for d in dates if d), key=lambda d: str(d)[:10], default=None)


def _offers(group: list[dict]) -> list[list[dict]]:
    """The records of one title and company, by offer: those whose places fit (places_fit) and ad texts are the same
    (_same_text), whatever their source; then all of them when each source is in one offer only and every two places
    fit (the same offer seen by several sources whose texts differ or are missing)."""
    offer_of = list(range(len(group)))

    def find(i):
        while offer_of[i] != i:
            i = offer_of[i]
        return i

    for i in range(len(group)):
        for k in range(i + 1, len(group)):
            if find(i) != find(k) and places_fit(group[i], group[k]) and _same_text(group[i], group[k]):
                offer_of[find(k)] = find(i)
    offers = defaultdict(list)
    for i, record in enumerate(group):
        offers[find(i)].append(record)
    offers = list(offers.values())
    sources = [s for offer in offers for s in {s for r in offer for s in str(r.get("source")).split(", ")}]
    if len(offers) > 1 and len(set(sources)) == len(sources) and all(
            places_fit(a, b) for i, a in enumerate(group) for b in group[i + 1:]):
        return [group]
    return offers


def same_offers(records: list[dict]) -> list[list[dict]]:
    """The records of `records` that are one offer, by offer of at least two: the same title (norm) and company (company; a
    company name given) and one offer by _offers. A record's source may name several sources ("arbeitnow, ashby")."""
    groups: dict[tuple, list[dict]] = defaultdict(list)
    for record in records:
        name = company(record.get("company_name"))
        if name:
            groups[(norm(record.get("title")), name)].append(record)
    return [offer for group in groups.values() if len(group) > 1 for offer in _offers(group) if len(offer) > 1]


def one_job_per_offer(records: list[dict]) -> list[dict]:
    """`records`, one per record_key, as jobs: the records of one offer (same_offers) are one job: the record found
    first (date_found, then source) with "sources" (its own first), "also_found" and the latest date_posted of them
    all. Each job at its first record's place in `records`."""
    merged: dict[int, dict | None] = {}   # id(record) → its job, None for a record held by another
    for offer in same_offers(records):
        first, *others = sorted(offer, key=lambda r: (r.get("date_found") or "", r.get("source") or ""))
        job = {**first, "sources": list(dict.fromkeys(r.get("source") for r in [first, *others])),
               "also_found": others}
        job["date_posted"] = latest_date(r.get("date_posted") for r in offer)
        for record in offer:
            merged[id(record)] = None
        merged[id(offer[0])] = job
    return [merged.get(id(r), r) for r in records if merged.get(id(r), r) is not None]
