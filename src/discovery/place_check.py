"""Which jobs are doubtful, before anything else checks them: the reasons, each with its subject, from the job's own
words, with no AI and no request. One subject: "place", for an on-site or hybrid job the keep filter keeps
(`BaseSource._matches_profile`) whose place field may be wrong. Its place is not found ("Spain"), is only a region or a
province ("CT, Spain"), or is near while the title names a far town ("Associate Legal Zaragoza" in "Barcelona"), or the
ad names one just after a word that says where the work is (`_WORKPLACE`: "ubicado en", "centro de trabajo").

`decide` gives the result for a doubtful job from the towns its ad gives and the ad's words that say them."""

import re
import unicodedata
from typing import NamedTuple

import db
from config import apply_search
from discovery.places import (DEFAULT_NEARBY_KM, distance_km, names_town, outside_country, profile_cities, profile_country,
                              remote_only, starts_near_town, town_km, within_reach, without_unknown_cities)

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


class Doubt(NamedTuple):
    subject: str
    reason: str


TOO_FAR, FINE, UNSURE = "Too far", "Fine", "Unsure"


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
    """Why the job's place is doubtful; [] for a remote job and for a place already too far, which the keep filter drops."""
    location = job.get("location") or ""
    if job.get("remote") or remote_only(location):
        return []
    near = within_reach(location, profile)
    if near is False or near is None and outside_country(location, profile):
        return []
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


def doubts(job: dict, profile: dict) -> list[Doubt]:
    """The reasons the job is doubtful, each with its subject; [] when it is not."""
    return [Doubt("place", reason) for reason in _place_doubts(job, profile)]


def searched_profile(conn, profile: dict) -> dict:
    """The profile with its search saved in Turso (else config/profiles.yaml's), its unknown cities left out."""
    search = db.get_profile_search(conn, profile["_name"])
    return without_unknown_cities(apply_search(profile, search) if search else profile)[0]


def doubtful_jobs(conn, profile: dict, jobs: list[dict]) -> dict[int, dict[str, list[str]]]:
    """The reasons each of `jobs` is doubtful, by job id then subject ({} when it is not), for the profile's search
    (searched_profile)."""
    profile = searched_profile(conn, profile)
    checked = {}
    for job in jobs:
        reasons = checked[job["id"]] = {}
        for doubt in doubts(job, profile):
            reasons.setdefault(doubt.subject, []).append(doubt.reason)
    return checked


def _says(job: dict, words: str | None) -> bool:
    """True when the job's title, place or ad holds these words, whole, compared without accents, case, Markdown marks
    and extra spaces."""
    words, *texts = (" ".join(_plain(text).lower().split())
                     for text in (words, job.get("title"), job.get("location"), job.get("description")))
    return bool(words) and any(re.search(rf"(?<!\w){re.escape(words)}(?!\w)", text) for text in texts)


def decide(job: dict, profile: dict, towns: list[tuple[str, str]], words: str | None) -> Decision:
    """Whether the job is too far, from its `towns` (name, country; with no known country, the profile's) and the ad's
    `words` that say them. FINE: a town is within `nearby_km`. TOO_FAR: each is farther, or in another country. UNSURE:
    no town, words the job does not hold, or none near and a town not found, only a region that holds a near one, or a
    far one whose name starts a near one's ("La Roca": La Roca del Vallès)."""
    towns = [(town.strip(), country) for town, country in towns if (town or "").strip()]
    if not towns or not _says(job, words):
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
