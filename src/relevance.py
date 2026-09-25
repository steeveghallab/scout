"""
src/relevance.py — relevance score of a job against a profile's keywords.

Pure functions, no I/O. A job scores TITLE_WEIGHT for each distinct keyword found in its title,
DESCRIPTION_WEIGHT for each keyword found only in its description, and 0 when its title contains
an exclude word. The score ranks jobs; nothing is ever filtered out or deleted because of it.

Matching is word-based ("RTE" does not match "shortest"), ignores accents ("e" matches "é",
"n" matches "ñ") and ignores capitals — except for the terms listed in `case_sensitive`, which
must match with the same capitals ("SAFe" does not match "safe").

Profile config (all optional, under the profile's `relevance:` block):
    synonyms:        {alias: keyword}  — the alias counts as that keyword; a keyword can itself
                                         be an alias of another keyword, so both count once
    extra_terms:     {term: keyword}   — more words that count as a keyword (translations);
                     or [term, ...]      a plain list entry counts as itself
    exclude:         [word, ...]       — a title containing one of these scores 0
    case_sensitive:  [term, ...]       — terms matched with exact capitals
"""

import re
import unicodedata
from dataclasses import dataclass

TITLE_WEIGHT = 3
DESCRIPTION_WEIGHT = 1


@dataclass(frozen=True)
class Rules:
    # (label counted in the score, compiled pattern, case_sensitive)
    terms: tuple[tuple[str, re.Pattern, bool], ...]
    exclude: tuple[re.Pattern, ...]


def strip_accents(text: str | None) -> str:
    decomposed = unicodedata.normalize("NFKD", text or "")
    return "".join(c for c in decomposed if not unicodedata.combining(c))


def _pattern(term: str, case_sensitive: bool) -> re.Pattern:
    text = strip_accents(term).strip()
    if not case_sensitive:
        text = text.lower()
    words = [re.escape(w) for w in text.split()]
    return re.compile(r"(?<!\w)" + r"\s+".join(words) + r"(?!\w)")


def build_rules(keywords: list[str], relevance: dict | None = None) -> Rules:
    """Compile a profile's keywords and `relevance:` block into matching rules."""
    relevance = relevance or {}
    synonyms = relevance.get("synonyms") or {}
    extra = relevance.get("extra_terms") or {}
    if isinstance(extra, list):
        extra = {term: term for term in extra}
    case_sensitive = {strip_accents(t) for t in relevance.get("case_sensitive") or []}

    pairs: list[tuple[str, str]] = []  # (term to find, label it counts as)
    for keyword in keywords:
        pairs.append((keyword, synonyms.get(keyword, keyword)))
    for alias, keyword in synonyms.items():
        pairs.append((alias, synonyms.get(keyword, keyword)))
    for term, keyword in extra.items():
        pairs.append((term, synonyms.get(keyword, keyword)))

    seen: set[str] = set()
    terms = []
    for term, label in pairs:
        if not term or term in seen:
            continue
        seen.add(term)
        cs = strip_accents(term) in case_sensitive
        terms.append((label, _pattern(term, cs), cs))

    exclude = tuple(_pattern(w, False) for w in relevance.get("exclude") or [] if w)
    return Rules(terms=tuple(terms), exclude=exclude)


def is_excluded(title: str | None, rules: Rules) -> bool:
    folded = strip_accents(title).lower()
    return any(p.search(folded) for p in rules.exclude)


def score_job(title: str | None, description: str | None, rules: Rules) -> tuple[int, list[str]]:
    """Return (score, matched_keywords). matched_keywords follows the profile's keyword order."""
    if is_excluded(title, rules):
        return 0, []
    title_raw = strip_accents(title)
    desc_raw = strip_accents(description)
    title_low = title_raw.lower()
    desc_low = desc_raw.lower()

    points: dict[str, int] = {}
    for label, pattern, cs in rules.terms:
        if points.get(label) == TITLE_WEIGHT:
            continue
        if pattern.search(title_raw if cs else title_low):
            points[label] = TITLE_WEIGHT
        elif label not in points and pattern.search(desc_raw if cs else desc_low):
            points[label] = DESCRIPTION_WEIGHT
    return sum(points.values()), list(points)
