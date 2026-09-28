"""Work mode of a job from its ad's own words: 'remote' (full remote), 'hybrid' (partial home
office) or None (nothing said).

Full remote → `remote: True`. Hybrid → `remote: False`, tag "hybrid", "(hybrid)" after the location,
still kept by the plugins that use it (see `keep_hybrid`). The bare word "remote" also means remote
support, remote sensing, etc., so only phrases about how the job is done count.
Used by jobup_ch, jobs_ch, indeed_es, indeed_fr.
"""

import re

# Full remote: the job can be done from anywhere / entirely remotely.
FULL_REMOTE_RE = re.compile(
    r"\b(fully[\s-]remote|full[\s-]remote|100\s?%\s?remote|remote[\s-](?:first|only)"
    r"|remote (?:position|role|job)|work(?:ing)?(?: remotely)? from anywhere|location\s*:\s*remote"
    r"|t[ée]l[ée]travail (?:à )?100\s?%|t[ée]l[ée]travail (?:complet|total|int[ée]gral)"
    r"|100\s?%\s?(?:en )?t[ée]l[ée]travail|full[\s-]t[ée]l[ée]travail"
    r"|100\s?%\s?(?:en )?remoto|(?:totalmente|completamente) (?:en )?remoto|remoto al 100"
    r"|teletrabajo (?:al )?100\s?%|100\s?%\s?(?:en )?teletrabajo|full[\s-]remoto)", re.I)
REMOTE_TITLE_RE = re.compile(r"\bremote\b", re.I)
# Partial: some home office / remote days (hybrid).
PARTIAL_RE = re.compile(
    r"\b(remote[\s-]?(?:work(?:ing)?|options?|possible|friendly|basis|days?)|work(?:ing)? remotely"
    r"|\d+\s?%\s?remote|home[\s-]?office|homeoffice|work(?:ing)? from home|hybrid|hybride"
    r"|t[ée]l[ée]travail|mobiles? arbeiten|h[ií]brid[oa]|teletrabajo|\d+ d[ií]as? (?:de )?remoto)\b",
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
    flags remote whose ad describes partial home office is 'hybrid'."""
    if REMOTE_TITLE_RE.search(title or "") or _said(FULL_REMOTE_RE, title) or _said(FULL_REMOTE_RE, text):
        return "remote"
    if _said(PARTIAL_RE, text):
        return "hybrid"
    return "remote" if site_says_remote else None


def keep_hybrid(normalized: dict) -> bool:
    """True for a hybrid job: kept by the plugin's `_matches_profile` although it is not remote."""
    return "hybrid" in (normalized.get("tags") or [])
