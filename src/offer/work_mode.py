"""Work mode of a job from its ad's own words: 'remote' (full remote), 'hybrid' (hybrid work, or a
split of office and home days), 'onsite' (at a set place all week) or None (nothing clear said).

Full remote → `remote: True`. Hybrid → `remote: False`, tag "hybrid", "(hybrid)" after the location,
kept like an on-site job (`BaseSource._matches_profile`). On-site → `remote: False`. The bare word "remote" also means remote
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
    r"|100\s?%\s?(?:en )?remoto|(?:totalmente|completamente) (?:en )?remot[oa]|remoto al 100"
    r"|[íi]ntegramente en (?:r[ée]gimen de )?teletrabajo"
    r"|teletrabajo (?:al )?100\s?%|100\s?%\s?(?:en )?teletrabajo|full[\s-]remoto)(?!\w)", re.I)
REMOTE_TITLE_RE = re.compile(r"\bremot(?:e|[oa]s?)\b", re.I)   # "Remote", "Remoto", "Remota"
# "Teletrabajo" in the title, not a part of the time or a possibility ("teletrabajo parcial", "50% teletrabajo").
TELEWORK_TITLE_RE = re.compile(r"(?<!posibilidad de )(?<!opci[oó]n de )(?<!%)(?<!% )\bteletrabajo\b"
                               r"(?!\s*(?:parcial|opcional|ocasional|\(?\d))", re.I)
REMOTE_JOB_RE = re.compile(r"\bempleo remoto\b", re.I)   # Indeed Spain's "Ubicación del trabajo: Empleo remoto"
# A split of office and home days (hybrid): a share of remote or teletrabajo below 100 % ("50% remote", "teletrabajo
# en un 50%"), or 1 to 4 days a week next to a home or office word ("2 days from home", "two days from home",
# "onsite twice per week"; "25 days holiday" is no split). The home words alone ("home office", "remote-friendly",
# "télétravail") are vague: no work mode.
_HOME = (r"(?:home[\s-]?office|homeoffice|(?:from|at) home|remot\w*|t[ée]l[ée]travail|teletrabajo|telearbeit"
         r"|mobiles? arbeiten)")
_AT = (rf"(?:{_HOME}|on-?site|in[- ]office|(?:the|our) office|presencial\w*|(?:en|la) oficina|sur site"
       r"|au bureau|pr[eé]sentiel|im b[üu]ro)")
_NUM = r"(?:[1-4]|one|two|three|four|uno?|dos|tres|cuatro|deux|trois|quatre|einen?|zwei|drei|vier)"
_DAYS = (rf"(?:\b{_NUM}\s?(?:days?|d[ií]as?|jours?|j|tag(?:e|en)?)\b"
         r"|\b(?:once|twice|[1-4] times) (?:a|per) week)")
_SHARE = r"\b(?!(?:100|0+)\s?%)\d+\s?%"
SPLIT_RE = re.compile(
    rf"({_SHARE}\s?remote|{_SHARE}\s?(?:de |en )?teletrabajo\b"
    rf"|\bteletrabajo\s*\(?(?:(?:de|en|al|del|hasta|un|el)\s+){{0,3}}{_SHARE}"
    rf"|{_DAYS}[^.;\n]{{0,30}}?{_AT}|{_AT}[^.;\n]{{0,30}}?{_DAYS})", re.I)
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
# A job at a set place all week (on-site): five days a week or Monday to Friday next to a work place, or a place
# said to be the whole job ("fully on-site", "100 % presencial").
_ALL_WEEK = (r"(?:(?:five|5|cinco|cinq|f[üu]nf)\s+(?:full\s+)?(?:days?|d[ií]as|jours|tagen?)\s*"
             r"(?:/|a la|a|per|each|every|por|par|pro|die|in der)\s*(?:week|semana|semaine|woche)"
             r"|monday\s*(?:to|through|-|–)\s*friday|lunes a viernes|lundi au vendredi|montags? bis freitags?)")
_SET_PLACE = (r"(?:on[- ]?site|in[- ]office|in[- ]person|(?:in|at|from) (?:the|our) (?:[\w-]+ ){0,2}offices?"
              r"|(?:client|customer)(?:['’]?s)? (?:site|office|location|premises)"
              r"|presencial(?:mente)?|en (?:la|las|nuestras?) oficinas?|(?:instalaciones|oficinas?) del cliente"
              r"|sur site|au bureau|dans nos bureaux|en pr[eé]sentiel|chez le client"
              r"|im b[üu]ro|in unserem b[üu]ro|vor ort|beim kunden)")
_WHOLE_JOB = (r"(?:(?:fully|full[- ]time|100\s?%)\s+(?:on[- ]?site|in[- ]office|office[- ]based|in[- ]person)"
              r"|(?:100\s?%|totalmente|completamente)\s+presencial|presencial (?:al )?100\s?%"
              r"|100\s?%\s+(?:en pr[eé]sentiel|sur site|au bureau|vor ort|im b[üu]ro))")
ALL_WEEK_RE = re.compile(rf"(?<!\w)(?:{_ALL_WEEK}[^.;\n]{{0,40}}?{_SET_PLACE}|{_SET_PLACE}[^.;\n]{{0,40}}?{_ALL_WEEK}"
                         rf"|{_WHOLE_JOB})(?!\w)", re.I)
# In the same clause, a limited time ("for the first three months") or a choice with remote ("or from home").
_LIMITED_RE = re.compile(r"\b(?:first|initial\w*|onboarding|probation|primer\w*|premi[eè]r\w*|ersten?)\b", re.I)
_CHOICE_RE = re.compile(rf"(?:/|\b(?:or|o|ou|oder)\b)[^.;\n]*?{_HOME}|{_HOME}\s*(?:/|\b(?:or|o|ou|oder)\b)", re.I)
# The job said to be on-site in Spanish ("Empleo presencial", "Modalidad: PRESENCIAL"), with no word on the whole week.
ONSITE_ES_RE = re.compile(r"\b(?:(?:empleo|puesto(?: de trabajo)?|trabajo) presencial"
                          r"|modalidad(?: de trabajo)?[\s:*]+presencial|sin modalidad de teletrabajo)\b", re.I)
# Remote work the same ad offers ("Modalidad de trabajo remoto", "trabajo en remoto"): with ONSITE_ES_RE, not clear.
REMOTE_OFFER_RE = re.compile(r"\b(?:modalidad(?: de trabajo)?[\s:*]+(?:en )?|trabajo (?:en )?)remot[oa]\b", re.I)
_HOME_RE = re.compile(rf"\b{_HOME}", re.I)
# Full remote said of the company ("a fully remote organization"), not of the job.
_COMPANY_RE = re.compile(r"\s+(?:and [\w\s-]{1,30}? |first )?(?:organi[sz]ation|company|team|environment|culture|workforce)\b",
                         re.I)
# A phrase right after a negation ("ni teletrabajo", "no contemplamos híbrido", "pas de télétravail")
# says the opposite; so does one a little further after "no se requiere" ("No se requiere asistencia presencial").
_NEGATION_RE = re.compile(r"\b(?:(?:no|ni|sin|not|pas de|sans|kein\w*|nicht)\b[^.;:\n]{0,20}"
                          r"|no (?:se )?(?:requiere|exige|precisa|necesita)\b[^.,;:\n]{0,25})\Z", re.I)
# A phrase answered by a colon and a no-answer that ends its field ("Remote Position: No"; "Remote Position: No
# Region: Europe", the next field written on the same line) says the opposite.
_NO_ANSWER_RE = re.compile(r"\s*:\s*(?:no|none|false|n/a|ninguno|non|nein)\s*(?:$|[.,;|)]|(?-i:[A-Z]))", re.I | re.M)


def _no_bold(text: str | None) -> str:
    """The text without its Markdown bold marks ("Modelo de trabajo **híbrido.**")."""
    return (text or "").replace("**", "")


def _negated(text: str, start: int) -> bool:
    """True when a negation comes right before `start`."""
    return bool(_NEGATION_RE.search(text[max(0, start - 50):start]))


def _said(pattern: re.Pattern, text: str, not_before: re.Pattern | None = None) -> bool:
    """True when the pattern matches somewhere not negated, not answered by a no-answer and not followed by
    `not_before`."""
    text = text or ""
    return any(not _negated(text, m.start()) and not _NO_ANSWER_RE.match(text, m.end())
               and not (not_before and not_before.match(text, m.end()))
               for m in pattern.finditer(text))


def _clause(text: str, m: re.Match) -> str:
    """The clause of the text (up to ".", ";" or a line end) around a match."""
    start = max(text.rfind(c, 0, m.start()) for c in ".;\n") + 1
    return text[start:m.end() + re.search(r"[.;\n]|$", text[m.end():]).start()]


def _days_from_home_a_week(text: str) -> bool:
    """True when days from home (HOME_DAYS_RE), not negated, are in a clause that names a week."""
    text = text or ""
    return any(WEEK_RE.search(_clause(text, m)) and not _negated(text, m.start())
               for m in HOME_DAYS_RE.finditer(text))


def _set_place_all_week(text: str) -> bool:
    """True when the job is at a set place all week (ALL_WEEK_RE), not negated, in a clause that names neither a
    limited time nor a choice with remote."""
    return any(not _negated(text, m.start()) and not _NO_ANSWER_RE.match(text, m.end())
               and not _LIMITED_RE.search(clause := _clause(text, m)) and not _CHOICE_RE.search(clause)
               for m in ALL_WEEK_RE.finditer(text))


def _on_site_in_spanish(text: str) -> bool:
    """True when the ad says the job is on-site (ONSITE_ES_RE), not negated, in a clause that names neither a
    limited time nor remote work outside a negation ("trabajo presencial y remoto")."""
    for m in ONSITE_ES_RE.finditer(text):
        clause = _clause(text, m)
        others = clause.replace(m.group(), " ", 1)
        if not _negated(text, m.start()) and not _LIMITED_RE.search(clause) and not _said(_HOME_RE, others):
            return True
    return False


def _says_both(text: str) -> bool:
    """True when the ad says the job is on-site and also offers remote work (REMOTE_OFFER_RE): not clear."""
    return _on_site_in_spanish(text) and _said(REMOTE_OFFER_RE, text)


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
    """'remote', 'hybrid', 'onsite' or None, from the title and the ad read together. The ad's words win over the site's
    remote flag. Hybrid work, or days from home a week, is 'hybrid' even when the title or the ad also names
    remote. A split of office and home days is 'hybrid' even when the title names remote; a full-remote phrase
    in the ad wins over a split. A set place all week is 'onsite' even when the title names remote or the ad says
    the company is fully remote; hybrid work, a split or a full-remote job in the ad wins over it. "Empleo remoto" is
    'remote', and "Empleo presencial" (ONSITE_ES_RE) 'onsite', when none of these nor the title says otherwise. An ad
    that says both (_says_both), or vague home words alone, say nothing: the site's flag decides."""
    title, text = _no_bold(title), _no_bold(text)
    whole = f"{title}\n{text}"
    if _hybrid_work(whole) or _days_from_home_a_week(whole):
        return "hybrid"
    all_week = _set_place_all_week(whole)
    if _said(FULL_REMOTE_RE, text, not_before=_COMPANY_RE if all_week else None):
        return "remote"
    if _said(SPLIT_RE, whole):
        return "hybrid"
    if all_week:
        return "onsite"
    if REMOTE_TITLE_RE.search(title) or _said(FULL_REMOTE_RE, title) or _said(TELEWORK_TITLE_RE, title):
        return "remote"
    if _said(REMOTE_JOB_RE, whole):
        return "remote"
    if _on_site_in_spanish(whole) and not _says_both(whole):
        return "onsite"
    return "remote" if site_says_remote else None


# Any word about each work mode, whatever it is said of ("firmar el contrato en remoto"): what an ad is picked on for a
# check of its work mode (other_mode_words).
_MODE_WORDS = {
    "remote": re.compile(rf"\b(?:{_HOME}|desde casa|teletrabaj\w*|teletreball\w*|(?:trabajo|trabajar) a distancia)", re.I),
    "hybrid": re.compile(rf"\b(?:{_HY}|(?:modalidad|modelo|jornada|formato) mixt[oa])\b", re.I),
    "onsite": re.compile(r"\b(?:presencial\w*|on[- ]?site|in[- ]office|sur site|pr[eé]sentiel)\b", re.I),
}


def modes_named(text: str) -> set[str]:
    """The work modes the text has a word of."""
    return {mode for mode, words in _MODE_WORDS.items() if words.search(_no_bold(text))}


def other_mode_words(label: str, title: str, location: str, description: str) -> list[str]:
    """The work modes the ad has a word of, beyond or against its `label` ("remote", "hybrid", "onsite" or "unknown"). For a
    label that is known, a word negated ("sin teletrabajo") does not count, and a hybrid one is agreed with by any word of
    hybrid work or a split of days."""
    title, description = _no_bold(title), _no_bold(description)
    text = f"{title}\n{(location or '').removesuffix(HYBRID_PLACE)}\n{description}"
    if label not in _MODE_WORDS:
        return sorted(modes_named(text))
    if label == "hybrid" and (_said(_MODE_WORDS["hybrid"], text) or work_mode(title, description) == "hybrid"):
        return []
    return [mode for mode, words in _MODE_WORDS.items() if mode != label and _said(words, text)]


ONSITE_RE = re.compile(r"\b(on-?site|in[- ]office|presencial|sur site|pr[eé]sentiel)\b", re.I)
# In the ad's text, "on-site" and "in-office" also name a customer visit or an event ("meet on-site with customers"):
# they count only about the job's own work ("work on-site", "an on-site role", "in-office only").
_ON_SITE = r"(?:on-?site|in[- ]office)"
ONSITE_JOB_RE = re.compile(
    rf"\b((?:work(?:ing)?|based|is(?: an?)?)\s+{_ON_SITE}|{_ON_SITE}\s+(?:role|position|job|work|only|basis)"
    r"|presencial|sur site|pr[eé]sentiel)\b", re.I)
# Tag of a job whose site's remote flag is loose (also set on hybrid or on-site jobs): the fetch keeps the job as
# remote, the jobs page does not show it as remote from that flag alone.
LOOSE_REMOTE = "loose_remote"
# Tag of a job whose site sets it on-site: the jobs page shows it on-site when its words say neither remote nor hybrid.
ONSITE = "onsite"
# Written after the location of a hybrid job
HYBRID_PLACE = " (hybrid)"
# Sources whose plugin reads the work mode from the ad's words only, and those whose ad's words win over the site's own
# setting. Any other source's setting, or its board, comes before the words.
WORDS_ONLY = {"adzuna", "careerjet", "linkedin"}
WORDS_FIRST = {"greenhouse", "indeed_es", "indeed_fr", "infojobs_api", "jobfluent", "jobup_ch", "kairosds", "lever",
               "recruitee", "smartrecruiters", "talent_com_fr", "wellfound", "workable"}

# Sources whose remote setting, or whose remote-only board, is shown whatever hybrid words the ad holds. Not ashby: its
# Remote is also on hybrid jobs.
SHOWN_SITE_FIRST = {"dailyremote", "dynamite_jobs", "manfred", "paradigma_digital", "remote_es_list", "tecnoempleo",
                    "weworkremotely"}


def saved_label(remote: bool, tags: list) -> str | None:
    """The work mode a job is saved with: 'hybrid' (its tag), 'remote' or None."""
    return "hybrid" if "hybrid" in tags else "remote" if remote else None


def shown_work_mode(title: str, location: str, description: str, site_says_remote: bool, tags: list,
                    source: str = "") -> str:
    """The one work mode the jobs page shows: 'hybrid' when the fetch tagged it, else 'remote' when the site of `source`
    says so and is in SHOWN_SITE_FIRST (not tagged LOOSE_REMOTE), unless `work_mode` reads 'onsite' in the ad, else
    `work_mode` on the title, location and description (the site's remote flag not counted when tagged LOOSE_REMOTE),
    else 'onsite' when tagged ONSITE, or when the title or location says on-site (ONSITE_RE) or the description says the job is
    (ONSITE_JOB_RE), not negated, else 'unknown'. An ad that says both on-site and remote (_says_both) is 'unknown'
    when `work_mode` reads nothing else in it."""
    if "hybrid" in tags:
        return "hybrid"
    description = _no_bold(description)
    text = f"{location or ''}\n{description}"
    site_says_remote = site_says_remote and LOOSE_REMOTE not in tags
    if site_says_remote and source in SHOWN_SITE_FIRST:
        return "onsite" if work_mode(title, text) == "onsite" else "remote"
    if _says_both(text):
        return work_mode(title, text) or "unknown"
    on_site = (ONSITE in tags or _said(ONSITE_RE, f"{title or ''}\n{location or ''}")
               or _said(ONSITE_JOB_RE, description))
    return work_mode(title, text, site_says_remote) or ("onsite" if on_site else "unknown")


def saved_work_mode(source: str, title: str, location: str, description: str, remote: bool, tags: list) -> str | None:
    """The work mode of a saved job read again: its ad's words when they win for `source` (WORDS_FIRST, WORDS_ONLY). Words
    that say nothing keep the saved one, which may be the site's own setting; for a WORDS_ONLY source they give None."""
    saved = saved_label(remote, tags)
    if source not in WORDS_FIRST | WORDS_ONLY:
        return saved
    words = work_mode(title, f"{(location or '').removesuffix(HYBRID_PLACE)}\n{description or ''}")
    return words or (None if source in WORDS_ONLY else saved)


def _fold(text: str | None) -> str:
    """Lowercase, "ß" read as "ss", accents removed ("Cornellà" → "cornella")."""
    decomposed = unicodedata.normalize("NFKD", text or "")
    return "".join(c for c in decomposed if not unicodedata.combining(c)).lower().replace("ß", "ss")


def wants_remote(profile: dict | None) -> bool:
    """True when the profile's `locations` include "Remote" (case ignored)."""
    return any(str(loc).strip().lower() == "remote" for loc in ((profile or {}).get("locations") or []))


def names_place(location: str | None, places: list[str]) -> bool:
    """True when the location names one of the places (whole words, case and accents ignored):
    "Cornellà de Llobregat, CT, ES" names "Cornella"; "Gavàlia" does not name "Gavà"."""
    folded = _fold(location)
    return any(re.search(rf"\b{re.escape(_fold(p))}\b", folded) for p in places)
