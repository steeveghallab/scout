"""Which jobs are doubtful, before anything else checks them: the reasons, each with its subject, from the job's own
words, with no AI and no request. Three subjects.
"search": the title has no word of the profile's keywords, but for general ones (`_search_doubts`).
"work mode": the ad has words of another work mode than its label, or its label is unknown and the ad has a word about one
(`other_mode_words`).
"place", for an on-site or hybrid job, by its checked work mode when it has one (`with_checked_mode`), that the keep filter keeps
(`BaseSource._matches_profile`) whose place field may be wrong. Its place is not found ("Spain"), is only a region or a
province ("CT, Spain"), or is near while the title names a far town ("Associate Legal Zaragoza" in "Barcelona"), or the
ad names one just after a word that says where the work is (`_WORKPLACE`: "ubicado en", "centro de trabajo"). A job kept
as remote and found on-site or hybrid is also doubtful when its place is far.

`decide_mode` gives the work mode of a doubtful job from the AI's answer, `decide_search` whether it is outside the search. `decide` gives the result for a doubtful job from the towns its ad gives and the ad's words that say them."""

import json
import re
import unicodedata
from typing import NamedTuple

import db
from config import apply_search
from discovery.places import (DEFAULT_NEARBY_KM, distance_km, names_town, outside_country, profile_cities, profile_country,
                              remote_only, starts_near_town, town_km, within_reach, without_unknown_cities)
from discovery.work_mode import HYBRID_PLACE, modes_named, other_mode_words

# Words (folded) after which an ad names where the work is.
_WORKPLACE = re.compile(r"(?<!\w)(?:" + "|".join([
    r"ubicad[oa]s?", r"ubicacion", r"localizacion", r"lugar de trabajo", r"centros? de trabajo", r"zona",
    r"residencia", r"residir", r"trabajar en", r"oficinas?", r"sedes?", r"delegacion", r"planta", r"tiendas?", r"hotel", r"localidad",
    r"provincia", r"cerca de", r"en",
]) + r")(?!\w)|location:")   # "location:" also glued to the word before it ("EUR per YearLocation: Madrid", adzuna)
# A town's name starts at most this many words after one of them.
_WORDS_AFTER = 4
# The longest town names Scout looks for, in words ("El Pont de Vilomara i Rocafort").
_NAME_WORDS = 6
_SHORTEST_NAME = 4
# Everyday words (folded) of job ads that are also the name of a town ("Leroy Merlin", "Vallès Occidental").
_COMMON = set("aeropuerto aigues banos buen campo canales centro este fines grado merlin pacifico passatge peon plan planes plaza "
              "torres universidad valles ventas".split())
# A town's name after one of these is a street's ("calle Valencia").
_STREET = set("calle c carrer avenida avda av avinguda paseo passeig pg plaza placa ronda carretera ctra via".split())
_WORD = re.compile(r"[^\W_]+")
# What may stand between two words of one name.
_JOIN = re.compile(r"[ \t]+|[ \t]*[-'][ \t]*")
# The gender and plural ending of a word (folded) of more than 3 letters ("administrativas", "auxiliares")
_ENDING = re.compile(r"(?<=\w{3})[aeo]s?$")


class Doubt(NamedTuple):
    subject: str
    reason: str


PLACE, MODE, SEARCH = "place", "work mode", "search"      # the subjects
TOO_FAR, FINE, UNSURE = db.TOO_FAR, "Fine", "Unsure"
OUTSIDE = "Outside the search"      # a result on SEARCH, with FINE and UNSURE
# The results on MODE, with UNSURE; those of SHOWN_MODES replace the label on the jobs page (site/lib/jobs.ts)
REMOTE, HYBRID, ON_SITE, NOT_CLEAR, NOT_SAID = "Remote", "Hybrid", "On-site", "Not clear", "Not said"
SHOWN_MODES = (REMOTE, HYBRID, ON_SITE, NOT_CLEAR)
# The only reason of a job whose place is known and far: no question is needed
PLACED_FAR = "its place is far"


class Decision(NamedTuple):
    result: str                 # TOO_FAR, FINE or UNSURE
    town: str | None = None     # the town that decides: the near one, else the nearest far one
    km: float | None = None     # None for a town of another country the place data does not hold


def _plain(text: str | None) -> str:
    """The text without accents and Markdown marks, its capitals kept."""
    text = unicodedata.normalize("NFKD", (text or "").replace("’", "'"))
    return re.sub(r"[*_\\]", "", "".join(c for c in text if not unicodedata.combining(c)))


def _far_town(text: str, profile: dict, after_workplace_word: bool) -> str | None:
    """The first town farther than `nearby_km` the text names, with its distance ("Zaragoza, 255 km"): a capitalised
    name read as long as it goes ("Sant Pere de Ribes"); with `after_workplace_word`, only one that starts just after a
    word of _WORKPLACE, in the same sentence."""
    radius = profile.get("nearby_km", DEFAULT_NEARBY_KM)
    words = list(_WORD.finditer(text))
    ends = [m.end() for m in _WORKPLACE.finditer(text.lower())] if after_workplace_word else []
    i = 0
    while i < len(words):
        found = None
        if words[i][0][0].isupper() and (not after_workplace_word or _follows(text, words, i, ends)):
            found = _town_at(text, words, i, profile)
        if not found:
            i += 1
            continue
        name, km, after = found
        if km > radius and not (i and words[i - 1][0].lower() in _STREET):
            return f"{name}, {km:.0f} km"
        i = after
    return None


def _town_at(text: str, words: list[re.Match], i: int, profile: dict) -> tuple[str, float, int] | None:
    """The longest town name that starts at word `i`, its distance from the profile's cities and the word after it; None
    when none does."""
    for last in range(min(i + _NAME_WORDS, len(words)) - 1, i - 1, -1):
        if not all(_JOIN.fullmatch(text[a.end():b.start()]) for a, b in zip(words[i:last], words[i + 1:last + 1])):
            continue
        name = text[words[i].start():words[last].end()]
        if len(name) < _SHORTEST_NAME or name.lower() in _COMMON:
            continue
        km = town_km(name, profile)
        if km is not None:
            return name, km, last + 1
    return None


def _follows(text: str, words: list[re.Match], i: int, ends: list[int]) -> bool:
    """True when word `i` starts at most _WORDS_AFTER words after one of the `ends`, in the same sentence."""
    start = words[i].start()
    first = words[max(0, i - _WORDS_AFTER)].start()
    return any(first <= end <= start and not re.search(r"[.;!?\n]", text[end:start]) for end in ends)


def _place_doubts(job: dict, profile: dict) -> list[str]:
    """Why the job's place is doubtful; [] for a remote job and for a place already too far, which the keep filter drops
    unless the job was kept as remote (`with_checked_mode`): [PLACED_FAR]."""
    location = job.get("location") or ""
    if job.get("remote") or remote_only(location):
        return []
    near = within_reach(location, profile)
    if near is False or near is None and outside_country(location, profile):
        return [PLACED_FAR] if job.get("was_remote") else []
    reasons = []
    if near is None:
        reasons.append("its place is not found")
    elif not names_town(location):
        reasons.append("its place is only a region")
    for where, text, after in (("title", job.get("title"), False), ("ad", job.get("description"), True)):
        town = _far_town(_plain(text), profile, after)
        if town:
            reasons.append(f"its {where} names {town}")
    return reasons


def _mode_doubts(job: dict) -> list[str]:
    """Why the job's work mode (`work_modes`, the label of the jobs page) is doubtful; [] when it is not."""
    label = (json.loads(job.get("work_modes") or "[]") or ["unknown"])[0]
    return [f"labelled {label}, its ad has a word of {mode}" for mode in
            other_mode_words(label, job.get("title"), job.get("location"), job.get("description"))]


def _stems(text: str | None) -> set[str]:
    """The words of the text, without accents, case and _ENDING."""
    return {_ENDING.sub("", word) for word in _WORD.findall(_plain(text).lower())}


def _search_doubts(job: dict, profile: dict, general_words: list[str]) -> list[str]:
    """Why the job may be outside the profile's search: its title has no word of the keywords other than
    `general_words`; [] when it has one, or when the keywords have none."""
    words = _stems(" ".join(profile.get("keywords") or [])) - _stems(" ".join(general_words))
    return ["its title has no word of the search"] if words and not words & _stems(job.get("title")) else []


def with_checked_mode(job: dict, result: str | None) -> dict:
    """The job as remote, or not, by the result of the check of its work mode; as it is when the check does not say."""
    if result == REMOTE:
        return {**job, "remote": 1}
    if result in (HYBRID, ON_SITE):
        return {**job, "remote": 0, "was_remote": bool(job.get("remote"))}
    return job


def doubts(job: dict, profile: dict, general_words: list[str]) -> list[Doubt]:
    """The reasons the job is doubtful, each with its subject; [] when it is not. `general_words`:
    search_check.general_words of config/settings.yaml."""
    return ([Doubt(MODE, reason) for reason in _mode_doubts(job)]
            + [Doubt(PLACE, reason) for reason in _place_doubts(job, profile)]
            + [Doubt(SEARCH, reason) for reason in _search_doubts(job, profile, general_words)])


def reasons_of(job: dict, profile: dict, mode_result: str | None, general_words: list[str]) -> dict[str, list[str]]:
    """The reasons the job is doubtful, by subject, its place read with the result of the check of its work mode; a
    work mode no longer doubtful is the label's."""
    if _mode_doubts(job):
        job = with_checked_mode(job, mode_result)
    reasons = {}
    for doubt in doubts(job, profile, general_words):
        reasons.setdefault(doubt.subject, []).append(doubt.reason)
    return reasons


def searched_profile(conn, profile: dict) -> dict:
    """The profile with its search saved in Turso (else config/profiles.yaml's), its unknown cities left out."""
    search = db.get_profile_search(conn, profile["_name"])
    return without_unknown_cities(apply_search(profile, search) if search else profile)[0]


def doubtful_jobs(conn, profile: dict, jobs: list[dict], general_words: list[str]) -> dict[int, dict[str, list[str]]]:
    """The reasons each of `jobs` is doubtful, by job id then subject ({} when it is not), for the profile's search
    (searched_profile) and the work modes already checked."""
    modes = db.get_checks(conn, profile["_name"], MODE)
    profile = searched_profile(conn, profile)
    return {job["id"]: reasons_of(job, profile, (modes.get(job["id"]) or {}).get("result"), general_words) for job in jobs}


def says(job: dict, words: str | None) -> bool:
    """True when the job's title, place or ad holds these words, whole, compared without accents, case, Markdown marks
    and extra spaces."""
    words, *texts = (" ".join(_plain(text).lower().split())
                     for text in (words, job.get("title"), job.get("location"), job.get("description")))
    return bool(words) and any(re.search(rf"(?<!\w){re.escape(words)}(?!\w)", text) for text in texts)


def without_hybrid_mark(job: dict) -> dict:
    """The job with its place as its ad gives it: the "(hybrid)" Scout writes after it is not the ad's."""
    return {**job, "location": (job.get("location") or "").removesuffix(HYBRID_PLACE)}


# How much of the job is done from home, or that both are combined: with none, "teletrabajo" is a benefit or a possibility
_SHARE = re.compile(r"\d|\b(?:un|una|dos|tres|cuatro|algun[oa]?s?) (?:dia|tarde|jornada|semana|hora)|\bdias?\b|\bseman|\bmes\b|mensual"
                    r"|trimestr|lunes|martes|miercoles|jueves|viernes|parcial|mixt|principalmente|mayor|mitad|combina|presencial"
                    r"|oficina|\bdays?\b|\bweek|office|on[- ]?site")
# Mostly, not only, from home: hybrid, whatever the AI calls it; so are days from home in an ad that also says on-site
_MOSTLY = re.compile(r"\b(?:principalmente|mayoritariamente|mayormente|mainly|mostly)\b")
_DAYS = re.compile(r"\b(?:un|una|1|2|3|4|dos|tres|cuatro|algun[oa]?s?) (?:dias?|tardes?|jornadas?)\b|\b[1-9]\d?\s?%")
# On-site words said of customers, users or candidates, not of the job ("consultas presenciales")
_OTHERS = re.compile(r"\b(?:client|usuari|pacient|candidat|consultas|visitas|entrevistas|reuniones|atencion|atender)")
_REFUSED = re.compile(r"\b(?:no?|sin|not|ni)\b")


def _says_mode(mode: str, passages: list[str]) -> bool:
    """True when the passages have a word of the work mode, said of the job (_SHARE, _OTHERS, _REFUSED)."""
    text = _plain(" ... ".join(passages)).lower()
    named = modes_named(text)
    if mode == REMOTE:
        return "remote" in named
    if mode == HYBRID:
        return "hybrid" in named or "remote" in named and bool(_SHARE.search(text))
    if mode == ON_SITE:
        return ("onsite" in named and not _OTHERS.search(text)
                or "remote" in named and bool(_REFUSED.search(text)))
    return {"remote", "onsite"} <= named


def _unspaced(text: str | None) -> str:
    return "".join(_plain(text).lower().split())


def _passages(job: dict, words: str | None) -> list[str]:
    """The passages (separated by "...") of the AI's words; [] when the job does not hold each one, spaces not compared
    ("Remotely?N")."""
    passages = [p for p in re.split(r"\.{3}|…", words or "") if p.strip()]
    texts = [_unspaced(job.get(field)) for field in ("title", "location", "description")]
    return passages if all(any(_unspaced(p) in text for text in texts) for p in passages) else []


def decide_search(job: dict, match: str, words: str | None) -> str:
    """The result on whether the job matches the profile's search: OUTSIDE for a "no", FINE for a "yes", when the job holds
    the words that say what it is (_passages). Else UNSURE."""
    return {"no": OUTSIDE, "yes": FINE}.get(match, UNSURE) if _passages(job, words) else UNSURE


def decide_mode(job: dict, mode: str, words: str | None) -> str:
    """The result on the job's work mode (without_hybrid_mark): the AI's, when the job holds its words
    (_passages) and they say that work mode (_says_mode); HYBRID for work mostly from home, or for days from home in an ad that also says on-site. NOT_SAID needs no words. Else UNSURE."""
    if mode == NOT_SAID:
        return mode
    passages = _passages(job, words)
    if not passages or not _says_mode(mode, passages):
        return UNSURE
    text = _plain(words).lower()
    return HYBRID if mode == REMOTE and _MOSTLY.search(text) or mode == NOT_CLEAR and _DAYS.search(text) else mode


def placed_towns(location: str) -> list[tuple[str, str]]:
    """The towns (name, country) of a job's place ("Madrid, MD, Spain; Vic, Spain"), as `decide` reads them."""
    parts = [[p.strip() for p in place.split(",")] for place in location.split(";") if place.strip()]
    return [(p[0], p[-1] if len(p) > 1 else "") for p in parts]


def decide(job: dict, profile: dict, towns: list[tuple[str, str]], words: str | None) -> Decision:
    """Whether the job is too far, from its `towns` (name, country; with no known country, the profile's) and the ad's
    `words` that say them. FINE: a town is within `nearby_km`. TOO_FAR: each is farther, or in another country. UNSURE:
    no town, words the job does not hold, or none near and a town not found, only a region that holds a near one, or a
    far one whose name starts a near one's ("La Roca": La Roca del Vallès)."""
    towns = [(town.strip(), country) for town, country in towns if (town or "").strip()]
    if not towns or not says(job, words):
        return Decision(UNSURE)
    radius = profile.get("nearby_km", DEFAULT_NEARBY_KM)
    far, unclear = [], False
    for town, country in towns:
        abroad = outside_country(country, profile)
        place = f"{town}, {country if abroad else profile_country(profile)}"
        km = distance_km(place, profile_cities(profile))
        if km is not None and km <= radius:
            if names_town(place):
                return Decision(FINE, town, km)
            unclear = True
        elif not abroad and (km is None or starts_near_town(town, profile)):
            unclear = True
        else:
            far.append(Decision(TOO_FAR, town, km))
    if unclear:
        return Decision(UNSURE)
    return min(far, key=lambda d: float("inf") if d.km is None else d.km)
