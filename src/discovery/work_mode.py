"""Work mode of a job from its ad's own words: 'remote' (full remote), 'hybrid' (hybrid work, or a
split of office and home days) or None (nothing clear said).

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
# A split of office and home days (hybrid): a share of remote below 100 %, or 1 to 4 days a week next to a home or
# office word ("2 days from home", "two days from home", "onsite twice per week"; "25 days holiday" is no
# split). The home words alone ("home office", "remote-friendly", "télétravail") are vague: no work mode.
_HOME = (r"(?:home[\s-]?office|homeoffice|(?:from|at) home|remot\w*|t[ée]l[ée]travail|teletrabajo|telearbeit"
         r"|mobiles? arbeiten)")
_AT = (rf"(?:{_HOME}|on-?site|in[- ]office|(?:the|our) office|presencial\w*|(?:en|la) oficina|sur site"
       r"|au bureau|pr[eé]sentiel|im b[üu]ro)")
_NUM = r"(?:[1-4]|one|two|three|four|uno?|dos|tres|cuatro|deux|trois|quatre|einen?|zwei|drei|vier)"
_DAYS = (rf"(?:\b{_NUM}\s?(?:days?|d[ií]as?|jours?|j|tag(?:e|en)?)\b"
         r"|\b(?:once|twice|[1-4] times) (?:a|per) week)")
SPLIT_RE = re.compile(
    rf"(\b(?!100\s?%)\d+\s?%\s?remote|{_DAYS}[^.;\n]{{0,30}}?{_AT}|{_AT}[^.;\n]{{0,30}}?{_DAYS})", re.I)
# Days from home in a clause that names a week ("work from home two days a week") beat a full-remote phrase.
HOME_DAYS_RE = re.compile(rf"({_DAYS}[^.;\n]{{0,30}}?{_HOME}|{_HOME}[^.;\n]{{0,30}}?{_DAYS})", re.I)
WEEK_RE = re.compile(r"\b(?:weeks?\b|weekly|semanas?\b|semaines?\b|woche|w[öo]chentlich)", re.I)
# "hybrid" as a way of working, not a mixed profile, technology, method or product ("profil hybride", "hybrid
# cloud", "hybrid delivery", "hypercasual, hybrid"): a work word next to it ("hybrid model", "modalidad híbrida",
# "hybrid or remote"), days ("Hybrid, 2 days per week"), a field of its own ("London | Hybrid", "(Hybrid)",
# "#LI-Hybrid"), or a role placed ("a hybrid role based in London").
_HY = r"(?:hybrid(?:e[nrs]?)?|h[ií]brid[oa]s?)"
_HYBRID = (rf"(?<!profil )(?<!profile )(?<!perfil )({_HY})(?!\w)"
           r"(?!\s*(?:cloud|app|mobile|multi|vehicle|car|engine|energy|infra|architect|solution|integration"
           r"|environment|system|it\b|de (?:business|product|tech|profil)|profile|skill))")
_OR = r"\s*(?:/|\bor\b|\bo\b|\boder\b|\bou\b)\s*"
_WORK_AFTER = (r"(?:\s*(?:and|&|y|et|und)\s+flexib\w+)?[\s-]?(?:work\w*|model\w*|mode\b|set-?up|schedule|polic\w*"
               rf"|arrangement\w*|pattern|basis|format\w*|option\w*|opportunit\w*|arbeit\w*|{_AT}"
               r"|de (?:trabajo|teletrabajo)|(?:en|in) (?-i:[A-Z]))"
               rf"|{_OR}(?:full[\s-]?remote|{_AT}|office)")
_WORK_BEFORE = (r"(?<!\w)(?:work\w*|arbeit\w*|remot\w*|on-?site|office(?:[\s-]based)?|oficina|presencial\w*|teletrabajo"
                r"|t[ée]l[ée]travail|travail|modelo|modalidad|modalitat|modality|formato?|jornada|trabajo|forma"
                r"|posici[oó]n|puesto|vacante|mode|location|setup|set-up|pattern|arrangement|model|basis|#li"
                r"|(?:role|position|job|setup|set-up|model|modalidad|modelo|posici[oó]n|puesto|stelle|poste)"
                r"\s+(?:is|es|ist|est))"
                rf"(?:[\s:(/,-]|{_OR})*(?:(?:in|on|en) )?(?:an? |un |una )?")
_PLACED = rf"\s+(?:role|position|job|opportunity)\b(?=[^.;:\n]*(?:\bbased\b|\blocated\b|\bin (?-i:[A-Z])|{_AT}|{_DAYS}))"
HYBRID_RES = (
    re.compile(rf"(?<!\w){_HYBRID}(?=(?:{_WORK_AFTER})|[^.;\n]{{0,20}}?{_DAYS}|{_PLACED}|\s*(?:$|[-–|)(:]))", re.I | re.M),
    re.compile(_WORK_BEFORE + _HYBRID, re.I),
    re.compile(r"(?:^|\s[-–|/•]\s*|\(|/\s?)" + _HYBRID, re.I | re.M))
# Hybrid named with remote as both offered ("hybrid and remote work policies"), or hybrid in one place while the
# ad names remote for another ("London (Hybrid) or Spain (Remote)"): the job can be done remotely, no hybrid job.
BOTH_RE = re.compile(rf"\b(?:{_HY}\s*(?:and|&|y|et|und)\s*(?:fully\s+)?remot\w*|remot\w*\s*(?:and|&|y|et|und)\s*{_HY})\b",
                     re.I)
PLACE_HYBRID_RE = re.compile(rf"(?-i:[A-Z])[\w.-]*\s*\(\s*{_HY}\s*\)", re.I)
REMOTE_PLACE_RE = re.compile(r"(?-i:[A-Z])[\w.-]*(?:\s*\(\s*remote\s*\)|,\s*remote\b)", re.I)
# A phrase right after a negation ("ni teletrabajo", "no contemplamos híbrido", "pas de télétravail")
# says the opposite.
_NEGATION_RE = re.compile(r"\b(no|ni|sin|not|pas de|sans|kein\w*|nicht)\b[^.;:\n]{0,20}$", re.I)
# A phrase answered by a colon and a no-answer that ends its field ("Remote Position: No"; "Remote Position: No
# Region: Europe", the next field written on the same line) says the opposite.
_NO_ANSWER_RE = re.compile(r"\s*:\s*(?:no|none|false|n/a|ninguno|non|nein)\s*(?:$|[.,;|)]|(?-i:[A-Z]))", re.I | re.M)


def _negated(text: str, start: int) -> bool:
    """True when a negation comes right before `start`."""
    return bool(_NEGATION_RE.search(text[max(0, start - 25):start]))


def _said(pattern: re.Pattern, text: str) -> bool:
    """True when the pattern matches somewhere not negated and not answered by a no-answer."""
    text = text or ""
    return any(not _negated(text, m.start()) and not _NO_ANSWER_RE.match(text, m.end())
               for m in pattern.finditer(text))


def _days_from_home_a_week(text: str) -> bool:
    """True when days from home (HOME_DAYS_RE), not negated, are in a clause that names a week."""
    text = text or ""
    for m in HOME_DAYS_RE.finditer(text):
        start = max(text.rfind(c, 0, m.start()) for c in ".;\n") + 1
        end = m.end() + re.search(r"[.;\n]|$", text[m.end():]).start()
        if WEEK_RE.search(text[start:end]) and not _negated(text, m.start()):
            return True
    return False


def _hybrid_work(text: str) -> bool:
    """True when "hybrid" names a way of working (HYBRID_RES), not negated, outside BOTH_RE and, when the ad
    names a remote place (REMOTE_PLACE_RE), outside a hybrid place (PLACE_HYBRID_RE)."""
    text = text or ""
    skip = [m.span() for m in BOTH_RE.finditer(text)]
    if REMOTE_PLACE_RE.search(text):
        skip += [m.span() for m in PLACE_HYBRID_RE.finditer(text)]
    return any(not any(a <= m.start(1) < b for a, b in skip)
               and not _negated(text, m.start(1))
               for pattern in HYBRID_RES for m in pattern.finditer(text))


def work_mode(title: str, text: str, site_says_remote: bool = False) -> str | None:
    """'remote', 'hybrid' or None, from the title and the ad read together. The ad's words win over the site's
    remote flag. Hybrid work, or days from home a week, is 'hybrid' even when the title or the ad also names
    remote. A split of office and home days is 'hybrid' even when the title names remote; a full-remote phrase
    in the ad wins over a split. Vague home words alone say nothing: the site's flag decides."""
    whole = f"{title or ''}\n{text or ''}"
    if _hybrid_work(whole) or _days_from_home_a_week(whole):
        return "hybrid"
    if _said(FULL_REMOTE_RE, text):
        return "remote"
    if _said(SPLIT_RE, whole):
        return "hybrid"
    if REMOTE_TITLE_RE.search(title or "") or _said(FULL_REMOTE_RE, title):
        return "remote"
    return "remote" if site_says_remote else None


ONSITE_RE = re.compile(r"\b(on-?site|in[- ]office|presencial|sur site|pr[eé]sentiel)\b", re.I)
# In the ad's text, "on-site" and "in-office" also name a customer visit or an event ("meet on-site with customers"):
# they count only about the job's own work ("work on-site", "an on-site role", "in-office only").
_ON_SITE = r"(?:on-?site|in[- ]office)"
ONSITE_JOB_RE = re.compile(
    rf"\b((?:work(?:ing)?|based|fully|100\s?%|is(?: an?)?)\s+{_ON_SITE}|{_ON_SITE}\s+(?:role|position|job|work|only|basis)"
    r"|presencial|sur site|pr[eé]sentiel)\b", re.I)
# Tag of a job whose site's remote flag is loose (also set on hybrid or on-site jobs): the fetch keeps the job as
# remote, the jobs page does not show it as remote from that flag alone.
LOOSE_REMOTE = "loose_remote"
# Tag of a job whose site sets it on-site: the jobs page shows it on-site when its words say neither remote nor hybrid.
ONSITE = "onsite"


def shown_work_mode(title: str, location: str, description: str, site_says_remote: bool, tags: list) -> str:
    """The one work mode the jobs page shows: 'hybrid' when the fetch tagged it, else `work_mode` on the
    title, location and description (the site's remote flag not counted when tagged LOOSE_REMOTE), else 'onsite'
    when tagged ONSITE, or when the title or location says on-site (ONSITE_RE) or the description says the job is
    (ONSITE_JOB_RE), not negated, else 'unknown'."""
    if "hybrid" in tags:
        return "hybrid"
    text = f"{location or ''}\n{description or ''}"
    site_says_remote = site_says_remote and LOOSE_REMOTE not in tags
    on_site = (ONSITE in tags or _said(ONSITE_RE, f"{title or ''}\n{location or ''}")
               or _said(ONSITE_JOB_RE, description))
    return work_mode(title, text, site_says_remote) or ("onsite" if on_site else "unknown")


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
