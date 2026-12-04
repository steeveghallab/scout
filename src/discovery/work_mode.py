"""Work mode of a job from its ad's own words: 'remote' (full remote), 'hybrid' (partial home
office) or None (nothing said).

Full remote → `remote: True`. Hybrid → `remote: False`, tag "hybrid", "(hybrid)" after the location,
kept like an on-site job (`BaseSource._matches_profile`). The bare word "remote" also means remote
support, remote sensing, etc., so only phrases about how the job is done count.
"""

import re
import unicodedata

# Full remote: the job can be done from anywhere / entirely remotely. Each phrase ends at a word end
# ("fully remote" is not "fully remotely").
FULL_REMOTE_RE = re.compile(
    r"\b(fully[\s-]remote|full[\s-]?remote|100\s?%\s?remote|remote[\s-](?:first|only)"
    r"|remote (?:position|role|job)|work(?:ing)?(?: remotely)? from anywhere|location\s*:\s*remote"
    r"|t[ée]l[ée]travail (?:à )?100\s?%|t[ée]l[ée]travail (?:complet|total|int[ée]gral)"
    r"|100\s?%\s?(?:en )?t[ée]l[ée]travail|full[\s-]t[ée]l[ée]travail"
    r"|100\s?%\s?(?:en )?remoto|(?:totalmente|completamente) (?:en )?remoto|remoto al 100"
    r"|teletrabajo (?:al )?100\s?%|100\s?%\s?(?:en )?teletrabajo|full[\s-]remoto)(?!\w)", re.I)
REMOTE_TITLE_RE = re.compile(r"\bremot(?:e|[oa]s?)\b", re.I)   # "Remote", "Remoto", "Remota"
# "hybrid" as a work mode, not a mixed profile or technology ("profil hybride", "hybrid cloud").
_HYBRID = (r"(?<!profil )(?<!profile )(?<!perfil )"
           r"(?:hybrid(?:e[nrs]?)?|h[ií]brid[oa]s?)"
           r"(?!\s*(?:cloud|app|mobile|multi|vehicle|car|engine|energy|infra|architect|solution|integration"
           r"|environment|system|it\b|de (?:business|product|tech|profil)|profile|skill))")
HYBRID_RE = re.compile(r"\b" + _HYBRID + r"\b", re.I)
# Partial: some home office / remote days (hybrid).
PARTIAL_RE = re.compile(
    r"\b(remote[\s-]?(?:work(?:ing)?|options?|possible|friendly|basis|days?)|work(?:ing)? remotely"
    r"|\d+\s?%\s?remote|home[\s-]?office|homeoffice|work(?:ing)? from home|" + _HYBRID +
    r"|t[ée]l[ée]travail|mobiles? arbeiten|teletrabajo|trabajo en remoto|\d+ d[ií]as? (?:de )?remoto)\b",
    re.I)
# A phrase right after a negation ("ni teletrabajo", "no contemplamos híbrido", "pas de télétravail")
# says the opposite.
_NEGATION_RE = re.compile(r"\b(no|ni|sin|not|pas de|sans|kein\w*|nicht)\b[^.;:\n]{0,20}$", re.I)


def _said(pattern: re.Pattern, text: str) -> bool:
    """True when the pattern matches somewhere not negated."""
    return any(not _NEGATION_RE.search(text[max(0, m.start() - 25):m.start()])
               for m in pattern.finditer(text or ""))


def work_mode(title: str, text: str, site_says_remote: bool = False) -> str | None:
    """'remote', 'hybrid' or None. The ad's words win over the site's remote flag: a job the site
    flags remote whose ad describes partial home office is 'hybrid'. An ad that names hybrid work is
    'hybrid' even when it also names a remote week or a remote option."""
    if REMOTE_TITLE_RE.search(title or "") or _said(FULL_REMOTE_RE, title):
        return "remote"
    if _said(HYBRID_RE, text):
        return "hybrid"
    if _said(FULL_REMOTE_RE, text):
        return "remote"
    if _said(PARTIAL_RE, text):
        return "hybrid"
    return "remote" if site_says_remote else None


ONSITE_RE = re.compile(r"\b(on-?site|in[- ]office|presencial|sur site|pr[eé]sentiel)\b", re.I)


def shown_work_mode(title: str, location: str, description: str, site_says_remote: bool, tags: list) -> str:
    """The one work mode the jobs page shows: 'hybrid' when the fetch tagged it, else `work_mode` on the
    title, location and description, else 'onsite' when they say on-site (not negated), else 'unknown'."""
    if "hybrid" in tags:
        return "hybrid"
    text = f"{title or ''}\n{location or ''}\n{description or ''}"
    return work_mode(title, text, site_says_remote) or ("onsite" if _said(ONSITE_RE, text) else "unknown")


def _fold(text: str | None) -> str:
    """Lowercase, accents removed ("Cornellà" → "cornella")."""
    decomposed = unicodedata.normalize("NFKD", text or "")
    return "".join(c for c in decomposed if not unicodedata.combining(c)).lower()


def wants_remote(profile: dict | None) -> bool:
    """True when the profile's `locations` include "Remote" (case ignored)."""
    return any(str(loc).strip().lower() == "remote" for loc in ((profile or {}).get("locations") or []))


def names_place(location: str | None, places: list[str]) -> bool:
    """True when the location names one of the places (whole words, case and accents ignored):
    "Cornellà de Llobregat, CT, ES" names "Cornella"; "Gavàlia" does not name "Gavà"."""
    folded = _fold(location)
    return any(re.search(rf"\b{re.escape(_fold(p))}\b", folded) for p in places)
