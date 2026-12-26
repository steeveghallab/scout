"""Where a job is, measured from the profile's cities, with GeoNames world data (download.geonames.org,
free, CC BY 4.0) kept offline in `cache/places/places.sqlite`: every populated place, every state or
region, every country, a country or region also under its names in the country's own languages
("España", "Catalunya"). `update_places` rebuilds it every `places.refresh_days`, and at once when it was
built by an older version of this code.

A location is read as "Place, Region, Country": the first part is the place, the other parts may name
its state or region ("CA", "Catalonia", "Cataluña") and its country ("Spain", "España", "ES", "ESP");
they narrow the places that share the name. A profile city must then name one place with people or an administrative seat,
else it is not found: `without_unknown_cities` leaves it out, `profile_cities` raises and asks for the region or
country ("San Diego, California, United States"), never guesses. A job's place shared by several places is the one closest to the profile's cities. An area
name ("Greater Munich Metropolitan Area", "Riyadh Region") is read as its place. A job's place that names no
place but a region or a province ("Asturias", "Bizkaia"), or its ISO 3166-2 code in the country named with it
("MD, Spain"), is read as its places with people or a seat, the nearest one counting; so is an unknown place
before a region and a country ("Centro-Madrid, MD, Spain"). A job's place that is a country or an unknown name is
not found.

The profile's country is its first city's. A remote job is open to it when its location or title names
that country, a region containing it (`_REGIONS`), one of the profile's `remote_countries` or the whole
world; it is limited to other countries when it names only others ("Remote – US only"); a location naming
countries decides alone, the title counts when it names none; a city, or
nothing, says nothing, except on a source whose remote job's place is where the person must live
(`REMOTE_PLACE_IS_RESIDENCE`): there a place in one of those countries opens it, a place only in others
("Remote · Manchester") limits it, before the title; a place with no people or seat counts when the name has no other. Its
words ("only", "must live in", "worldwide", "Europe") are read in every language Scout reads (`_WORDS`). When
its location and title name no country, its description's limits decide (`_LIMITS`): where the person must live
("must live in the US"), and where they may work ("authorized to work in the US", also open to the profile's
`work_permits`). Whatever its location names, a description that requires living in a town, province or region far
from the profile's cities closes it (`must_live_near`).
"""

import io
import math
import os
import re
import sqlite3
import time
import unicodedata
import zipfile
from functools import lru_cache
from pathlib import Path

from discovery.language import _LANGS

PLACES_DB = Path(os.environ.get("SCOUT_PLACES_DB")
                 or Path(__file__).resolve().parents[2] / "cache" / "places" / "places.sqlite")
DEFAULT_NEARBY_KM = 30
_DUMP_URL = "https://download.geonames.org/export/dump/"
# Raised when the place database is built differently: update_places then rebuilds an older one.
_DATA_VERSION = 6
# Feature codes of a place that is an administrative seat (capital, region seat…): never a hamlet.
_SEATS = {"PPLC", "PPLA", "PPLA2", "PPLA3", "PPLA4", "PPLA5", "PPLG"}
# Places of one name this close to each other are one place (London and the City of London).
_SAME_PLACE_KM = 5
# A town with this many people keeps its name from a country's name in another language (Spanish "Granada").
_TOWN_OVER_COUNTRY_POP = 20_000

_EU = set("AT BE BG HR CY CZ DK EE FI FR DE GR HU IE IT LV LT LU MT NL PL PT RO SK SI ES SE".split())
_EUROPE = _EU | set("GB IS LI NO CH AL AD BA BY FO GI GG IM JE XK MK MD MC ME RS SM UA VA RU AX".split())
_MIDDLE_EAST = set("AE BH EG IR IQ IL JO KW LB OM PS QA SA SY TR YE".split())
_AFRICA = set("DZ AO BJ BW BF BI CV CM CF TD KM CD CG CI DJ EG GQ ER SZ ET GA GM GH GN GW KE LS LR LY MG MW ML MR "
              "MU MA MZ NA NE NG RW ST SN SC SL SO ZA SS SD TZ TG TN UG ZM ZW EH".split())
_LATAM = set("AR BO BR CL CO CR CU DO EC SV GT HN MX NI PA PY PE PR UY VE".split())
_APAC = set("AU NZ CN JP KR IN ID MY PH SG TH VN HK TW PK BD LK NP KH LA MM MN BN FJ PG".split())
# Regions a remote job can be open to: name shown → countries.
_REGION_COUNTRIES = {
    "EU": _EU, "Europe": _EUROPE, "EMEA": _EUROPE | _MIDDLE_EAST | _AFRICA,
    "Schengen": _EU - {"CY", "IE"} | {"IS", "LI", "NO", "CH"}, "EEA": _EU | {"IS", "LI", "NO"},
    "UK and Ireland": {"GB", "IE"}, "DACH": {"DE", "AT", "CH"}, "Nordics": {"DK", "FI", "IS", "NO", "SE"},
    "Benelux": {"BE", "NL", "LU"}, "Iberia": {"ES", "PT"}, "Middle East": _MIDDLE_EAST,
    "MENA": _MIDDLE_EAST | {"DZ", "LY", "MA", "TN"}, "Africa": _AFRICA, "North America": {"US", "CA", "MX"},
    "LATAM": _LATAM, "Americas": {"US", "CA"} | _LATAM, "APAC": _APAC,
}
# The words of each language Scout reads (folded), around a remote job's place: `remote` says the job is
# remote, `filler` names no place ("only", "based", "must live in"), `world` opens it to every country,
# `regions` names a region of _REGION_COUNTRIES. A word that is a country's name or code ("de", "au", "so") or
# an article that begins a place name ("la", "le", "el") is never one of them.
_WORDS = {
    "en": {"remote": ["remote", "remotely"],
           "filler": ["only", "based", "fully", "100%", "100 %", "job", "jobs", "work", "working", "from", "anywhere in",
                      "all", "within", "in", "hq", "office", "offices", "candidate", "candidates", "residents of",
                      "resident", "residents", "must be", "must live", "must reside", "living", "residing"],
           "world": ["worldwide", "world", "global", "globally", "anywhere", "international", "earth"],
           "regions": {"EU": ["eu", "european union"], "Europe": ["europe", "european"], "EMEA": ["emea"],
                       "Schengen": ["schengen", "schengen area"], "EEA": ["eea"],
                       "UK and Ireland": ["uk&i", "uki", "uk and ireland"], "DACH": ["dach"],
                       "Nordics": ["nordics", "nordic", "scandinavia"], "Benelux": ["benelux"],
                       "Iberia": ["iberia", "iberian peninsula"], "Middle East": ["middle east"], "MENA": ["mena"],
                       "Africa": ["africa"], "North America": ["north america"],
                       "LATAM": ["latam", "latin america", "south america", "central america"],
                       "Americas": ["americas", "the americas"],
                       "APAC": ["apac", "asia pacific", "asia-pacific", "asia", "oceania"]}},
    "es": {"remote": ["remoto", "remota", "en remoto", "teletrabajo", "a distancia"],
           "filler": ["solo", "solamente", "unicamente", "exclusivamente", "desde", "en", "basado", "basada",
                      "ubicado", "ubicada", "trabajo", "candidatos", "candidatas", "cualquier lugar de", "residente",
                      "residentes", "residir", "residiendo", "que residan", "debe residir", "con residencia", "vivir",
                      "viviendo"],
           "world": ["todo el mundo", "cualquier lugar", "mundial", "internacional"],
           "regions": {"EU": ["ue", "union europea"], "Europe": ["europa", "europeo", "europea"],
                       "Schengen": ["espacio schengen"], "EEA": ["eee", "espacio economico europeo"],
                       "Nordics": ["paises nordicos", "escandinavia"], "Iberia": ["peninsula iberica"],
                       "Middle East": ["oriente medio", "oriente proximo"], "Africa": ["africa"],
                       "North America": ["america del norte", "norteamerica"],
                       "LATAM": ["latinoamerica", "america latina", "sudamerica", "america del sur", "centroamerica"],
                       "APAC": ["asia", "asia-pacifico", "asia pacifico", "oceania"]}},
    "fr": {"remote": ["teletravail", "en teletravail", "a distance", "distanciel"],
           "filler": ["uniquement", "seulement", "exclusivement", "depuis", "en", "base", "basee", "bases", "basees",
                      "situe", "situee", "candidats", "candidates", "partout en", "residant", "residante", "residents",
                      "residentes", "resider", "doit resider", "habitant", "habiter", "vivre", "domicilie",
                      "domiciliee"],
           "world": ["monde entier", "le monde entier", "partout dans le monde", "partout", "mondial"],
           "regions": {"EU": ["ue", "union europeenne"], "Europe": ["europe", "europeen", "europeenne"],
                       "Schengen": ["espace schengen"], "EEA": ["eee", "espace economique europeen"],
                       "UK and Ireland": ["royaume-uni et irlande"], "Nordics": ["pays nordiques", "scandinavie"],
                       "Iberia": ["peninsule iberique"], "Middle East": ["moyen-orient", "moyen orient", "proche-orient"],
                       "Africa": ["afrique"], "North America": ["amerique du nord"],
                       "LATAM": ["amerique latine", "amerique du sud", "amerique centrale"],
                       "Americas": ["ameriques", "les ameriques"],
                       "APAC": ["asie", "asie-pacifique", "asie pacifique", "oceanie"]}},
    "de": {"remote": ["fernarbeit", "telearbeit", "homeoffice", "mobiles arbeiten"],
           "filler": ["nur", "ausschliesslich", "von", "mit", "standort", "bewerber", "bewerberinnen",
                      "wohnsitz", "wohnhaft", "ansassig", "wohnen", "leben", "muss"],
           "world": ["weltweit", "uberall"],
           "regions": {"EU": ["europaische union"], "Europe": ["europa", "europaisch", "europaweit"],
                       "Schengen": ["schengen-raum", "schengenraum"], "EEA": ["ewr", "europaischer wirtschaftsraum"],
                       "Nordics": ["nordische lander", "skandinavien"], "Iberia": ["iberische halbinsel"],
                       "Middle East": ["naher osten", "nahost", "mittlerer osten"], "Africa": ["afrika"],
                       "North America": ["nordamerika"], "LATAM": ["lateinamerika", "sudamerika", "mittelamerika"],
                       "APAC": ["asien", "asien-pazifik", "ozeanien"]}},
    "pt": {"remote": ["remoto", "remota", "teletrabalho", "a distancia", "trabalho remoto"],
           "filler": ["apenas", "somente", "exclusivamente", "em", "a partir de", "baseado", "baseada", "candidatos",
                      "residente", "residentes", "residir", "morar", "resida", "residam", "viver"],
           "world": ["todo o mundo", "qualquer lugar", "mundial"],
           "regions": {"EU": ["ue", "uniao europeia"], "Europe": ["europa", "europeu", "europeia"],
                       "Nordics": ["paises nordicos", "escandinavia"], "Iberia": ["peninsula iberica"],
                       "Middle East": ["oriente medio"], "Africa": ["africa"], "North America": ["america do norte"],
                       "LATAM": ["america latina", "america do sul", "america central"],
                       "APAC": ["asia", "asia-pacifico", "oceania"]}},
    "ca": {"remote": ["remot", "remota", "teletreball", "a distancia"],
           "filler": ["nomes", "unicament", "sols", "des de", "a", "en", "basat", "basada", "resident", "residents",
                      "residir", "viure"],
           "world": ["tot el mon", "arreu del mon", "arreu", "mundial"],
           "regions": {"EU": ["ue", "unio europea"], "Europe": ["europa", "europeu", "europea"],
                       "Nordics": ["paisos nordics", "escandinavia"], "Iberia": ["peninsula iberica"],
                       "Middle East": ["orient mitja"], "Africa": ["africa"], "North America": ["america del nord"],
                       "LATAM": ["america llatina", "america del sud"], "APAC": ["asia"]}},
    "nl": {"remote": ["op afstand", "thuiswerk", "thuiswerken"],
           "filler": ["alleen", "uitsluitend", "enkel", "vanuit", "vanaf", "gevestigd", "kandidaten", "woonachtig",
                      "wonen", "wonend", "woonplaats", "inwoners van", "inwoner van", "moet"],
           "world": ["wereldwijd", "overal"],
           "regions": {"EU": ["europese unie"], "Europe": ["europa", "europees", "europese"],
                       "Nordics": ["noordse landen", "scandinavie"], "Iberia": ["iberisch schiereiland"],
                       "Middle East": ["midden-oosten", "midden oosten"], "Africa": ["afrika"],
                       "North America": ["noord-amerika", "noord amerika"],
                       "LATAM": ["latijns-amerika", "zuid-amerika", "midden-amerika"],
                       "APAC": ["azie", "azie-pacific", "oceanie"]}},
}
# Phrases (folded) after which an ad's description names where the person must live.
_MUST_LIVE = [
    r"(?:must|should|need to|needs to|required to)(?: currently)?(?: be)? (?:live|living|reside|residing"
    r"|based|located|resident|a resident)(?: in| of| within)",
    r"(?:debe|deben|debes|es necesario|imprescindible)(?: [a-z]+){0,2} (?:residir|vivir|estar (?:basado|basada"
    r"|ubicado|ubicada)) en",
    r"(?:solo|solamente|unicamente|exclusivamente) (?:para )?(?:candidatos |candidatas |personas )?"
    r"(?:residentes|que residan|ubicad[oa]s|basad[oa]s) en",
    r"(?:doit|devez|devra|devrez)(?: [a-z]+){0,2} (?:resider|habiter|vivre|etre (?:base|basee|situe|situee"
    r"|domicilie|domiciliee)) (?:en|au|aux|a)",
    r"(?:uniquement|seulement|exclusivement) (?:ouvert )?(?:aux |pour les )?(?:candidats |personnes )?"
    r"(?:residant|residents|bases|basees|situes) (?:en|au|aux|a)",
]
# Phrases of an ad's description (folded) that limit a remote job: to where the person lives (`lives`) or to where
# they may work (`permit`). `before` is followed by the countries or regions it names ("must live in the US",
# "authorized to work in the UK"); `after` follows them ("US residents only", "UK work permit"). English, Spanish and
# French: the languages every profile reads.
_LIMITS = {
    "lives": {
        "before": [*_MUST_LIVE,
                   r"(?:candidates|applicants|residents|people)(?: who are| currently)? (?:based|located|living|residing) in",
                   r"(?:open|available) (?:only )?to (?:candidates |applicants |residents |people )?in",
                   r"residents of"],
        "after": [r"(?:residents?|based)? ?only(?=\s*(?:[.;:!?)\],\n]|$))"],
    },
    "permit": {
        "before": [r"(?:authori[sz]ed|eligible|entitled|permitted|allowed|right|authori[sz]ation|permit|visa) to work (?:in|for)",
                   r"work (?:authori[sz]ation|permit|visa|rights?) (?:in|for)",
                   r"(?:permiso|autorizacion) (?:de trabajo|para trabajar) (?:en|para)",
                   r"autorizad[oa]s? (?:a|para) trabajar en",
                   r"(?:permis|autorisation) de travail (?:en|pour|au|aux)",
                   r"autorise(?:e|s|es)? a travailler (?:en|au|aux)"],
        "after": [r"work (?:authori[sz]ation|permit|visa)"],
    },
}
# The end of the countries a phrase names: the end of its sentence or its bracket.
_LIMIT_END = re.compile(r"[;!?\n()]|\.(?=\s|$)")
# Countries after these words are the ones left out ("candidates outside the United States only").
_LIMIT_EXCEPT = re.compile(r"(?<!\w)(?:outside(?: of)?|except|excluding|fuera de|excepto|salvo|hors de|en dehors de|sauf)(?!\w)")
_LIMIT_BEFORE = {kind: re.compile(r"(?<!\w)(?:" + "|".join(phrases["before"]) + r")(?!\w)")
                 for kind, phrases in _LIMITS.items()}
_LIMIT_AFTER = {kind: re.compile(r"(?<!\w)(?:" + "|".join(phrases["after"]) + r")(?!\w)")
                for kind, phrases in _LIMITS.items()}
# Where the person must live, as a town, province or region (_must_live_near): `_MUST_LIVE` and these phrases.
_LIVE_IN = re.compile(r"(?<!\w)(?:" + "|".join([
    *_MUST_LIVE,
    r"(?:necesit\w+|requier\w+|imprescindible|necesario|obligatorio) que (?:residas?|vivas?|residan|vivan) en",
    r"que no residan en",
    r"(?:abiert[oa]s?|disponibles?|dirigid[oa]s?) (?:solo |unicamente )?(?:a|para) (?:[a-z]+ ){0,3}residentes en",
    r"empadronad[oa]s?(?:/[oa]s?)? y residir en",
    r"(?P<bare>residencia(?: habitual| actual| fija)? en)",
    r"(?P<weak>(?:residir|vivir) en)",
]).replace(" ", r"\s+") + r")(?!\w)", re.I)
# "residencia en" after one of these words, or in an ad that says one of `_CARE_HOME`, is a care home.
_A_HOME = re.compile(r"(?<!\w)(?:la|las|una|nuestra|su|en|para|de|a|otra|cada|importante|nueva|gran)\s+$", re.I)
_CARE_HOME = re.compile(r"\b(?:mayores|tercera edad|geriatric\w*|ancianos|gerontolog\w*|residencias|residencia de)\b", re.I)
# "vivir en Madrid" is a requirement when one of these words follows ("es un requisito"); "residir en" also when it
# starts its sentence or list item.
_REQUIRED = re.compile(r"\b(?:requisito|imprescindible|obligatori[oa]|necesari[oa]|indispensable)\b", re.I)
# A place that is a wish, not a requirement.
_WISH = re.compile(r"\b(?:valora\w*|preferi\w*|preferent\w*|deseable\w*|ideal\w*|plus|prefer(?:red|ably|ence)|nice to have"
                   r"|souhait\w*|no\s+(?:es\s+|sera\s+)?(?:imprescindible|necesari[oa]|obligatori[oa]|indispensable|requisito)"
                   r"|(?:not|don't|doesn't)\s+(?:need|have|required|necessary|mandatory)|no\s+(?:need|debe\w*)|pas)\b", re.I)
_LIST_SPLIT = re.compile(r"\s*[,/]\s*|\s+[-–]\s+|\s+(?:y|e|o|u|or|and|ou|et)(?=\s|$)", re.I)
_TIME_ZONE = re.compile(r"time\s?-?zone|huso|zona horaria|fuseau", re.I)
# Words before a place's name ("la provincia de Barcelona", "or near Madrid"), and words a name can be followed by.
_BEFORE_PLACE = set("la el los las the le les l' a en in de del d' of or near cerca cercanias alrededores proximidades "
                    "provincia comunidad ciudad region zona area province city ville metropolitana greater".split())
_COMPASS = set("north south east west northern southern eastern western central norte sur este oeste".split())
_AFTER_PLACE = set("capital ciudad city area region provincia bay metropolitan metropolitana centro".split())
# Regions a remote job can be open to: name shown → countries; the folded names that mean it, in every language.
_REGIONS = {name: (countries, list(dict.fromkeys(n for words in _WORDS.values() for n in words["regions"].get(name, []))))
            for name, countries in _REGION_COUNTRIES.items()}
_WORLD = {w for words in _WORDS.values() for w in words["world"]}


def _any_of(words) -> str:
    """A regex matching any of the words whole, the longest first ("must live" before "must")."""
    return r"(?<!\w)(?:" + "|".join(re.escape(w) for w in sorted(set(words), key=len, reverse=True)) + r")(?!\w)"


_REMOTE = re.compile(_any_of(w for words in _WORDS.values() for w in words["remote"]))
_WORLD_RE = re.compile(_any_of(_WORLD))
# Names a job writes for a country that GeoNames does not list.
_COUNTRY_ALIASES = {"uk": "GB", "u.k.": "GB", "us": "US", "usa": "US", "u.s.": "US", "u.s": "US", "u.s.a.": "US", "america": "US",
                    "england": "GB", "scotland": "GB", "wales": "GB", "great britain": "GB", "britain": "GB",
                    "uae": "AE", "ksa": "SA"}
# A location is cut into parts at these marks; the words below are taken out of each part.
_PART_SPLIT = re.compile(r"[,;/|:()\[\]+•·–—]| - |-(?=remote\b)|(?<=\bremote)-|\bor\b|\band\b")
# Like _PART_SPLIT, but leaves "and" alone, so a country whose own name holds it ("Bosnia and
# Herzegovina") can be checked whole before being cut; _AND_SPLIT then cuts what isn't one.
_PART_SPLIT_KEEP_AND = re.compile(r"[,;/|:()\[\]+•·–—]| - |-(?=remote\b)|(?<=\bremote)-|\bor\b")
_AND_SPLIT = re.compile(r"\band\b")
# Like _FILLER, but leaves "the" alone: a country's own name can hold it ("Saint Vincent and the
# Grenadines").
_FILLER_NO_THE = re.compile(_any_of(w for words in _WORDS.values() for w in words["remote"] + words["filler"]))
_AREA = re.compile(r"^greater\s+|\s+(?:metropolitan\s+area|region|area)$", re.I)
_SANTA = re.compile(r"\bsta\.\s*", re.I)   # "Sta. Cruz de Tenerife" (tecnoempleo)
_WHOLE = re.compile(r"^\s*(?:anywhere\s+in|all)\s+", re.I)   # "Anywhere in Québec", "All France" (ashby)
_FILLER = re.compile(_any_of([w for words in _WORDS.values() for w in words["remote"] + words["filler"]] + ["the"]))
# Work-mode words: a location made only of them and the words above names no place ("Remote" is not Remote, Oregon).
_WORK_MODE = re.compile(r"\b(?:hybrid|flexible|on[\s-]?site|home[\s-]?office)\b|" + _WORLD_RE.pattern)
# A flag emoji: a pair of regional-indicator letters ("🇫🇷"), glued to a place name on some boards.
_FLAG = re.compile(r"[\U0001F1E6-\U0001F1FF]{2}")


def _fold(text: str | None) -> str:
    """Lowercase, "ß" read as "ss" ("Gießen" → "giessen"), accents removed, curly apostrophe made straight ("Fiorenzuola d’Arda" →
    "fiorenzuola d'arda"), a flag emoji removed ("Lyon 🇫🇷" → "lyon")."""
    decomposed = unicodedata.normalize("NFKD", (text or "").replace("’", "'"))
    stripped = _FLAG.sub("", decomposed)
    return " ".join("".join(c for c in stripped if not unicodedata.combining(c)).lower().replace("ß", "ss").split())


# ── building the data ─────────────────────────────────────────────────────────

def build_places(all_countries: Path, admin1: Path, countries: Path, alternate_names: Path, db_path: Path) -> None:
    """Build the place database from the four GeoNames files (allCountries.zip or its .txt,
    admin1CodesASCII.txt, countryInfo.txt, alternateNamesV2.zip or its .txt). Only populated places
    (feature class P) are kept, each under its name and its other names written in Latin letters; those
    with people or a seat also once with their region and province (`seat`). A country or region is kept
    under its English name, its codes and its names in the country's own languages (countryInfo's
    Languages), a country also under its names in the languages Scout reads (`_LANGS`: "Netherlands",
    "Países Bajos") that no town of `_TOWN_OVER_COUNTRY_POP` people has, neither historic nor colloquial; a province (ADM2) under its name and its names in those
    languages."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = db_path.with_suffix(".building")
    tmp.unlink(missing_ok=True)
    con = sqlite3.connect(tmp)
    con.executescript("""
        CREATE TABLE place (gid INTEGER, name TEXT, lat REAL, lon REAL, cc TEXT, admin1 TEXT, big INTEGER, pop INTEGER);
        CREATE TABLE region (name TEXT, cc TEXT, admin1 TEXT, pop INTEGER);
        CREATE TABLE country (name TEXT, cc TEXT, pop INTEGER);
        CREATE TABLE province (name TEXT, cc TEXT, admin1 TEXT, admin2 TEXT);
        CREATE TABLE seat (cc TEXT, admin1 TEXT, admin2 TEXT, lat REAL, lon REAL);
    """)
    # geonameid of each country and region → (its table, its codes and population, the country's own languages)
    languages, named, region_names = {}, {}, {}
    for line in countries.read_text(encoding="utf-8").splitlines():
        if line.startswith("#") or not line.strip():
            continue
        cols = line.split("\t")
        languages[cols[0]] = {lang.split("-")[0] for lang in cols[15].split(",") if lang}
        named[cols[16]] = ("country", [cols[0], int(cols[7] or 0)], languages[cols[0]])
        for n in {_fold(cols[0]), _fold(cols[1]), _fold(cols[4])} - {""}:
            con.execute("INSERT INTO country VALUES (?, ?, ?)", (n, *named[cols[16]][1]))
    for line in admin1.read_text(encoding="utf-8").splitlines():
        key, name, ascii_name, gid, *_ = line.split("\t") + ["", "", "", ""]
        cc, _, code = key.partition(".")
        named[gid.strip()] = ("region", [cc, code, 0], languages.get(cc, set()))
        region_names[gid.strip()] = {_fold(name), _fold(ascii_name), _fold(code)} - {""}
    if all_countries.suffix == ".zip":
        with zipfile.ZipFile(all_countries) as z:
            with z.open(z.namelist()[0]) as fh:
                _load_places(con, io.TextIOWrapper(fh, encoding="utf-8"), named, languages)
    else:
        with all_countries.open(encoding="utf-8") as fh:
            _load_places(con, fh, named, languages)
    for gid, names in region_names.items():
        con.executemany("INSERT INTO region VALUES (?, ?, ?, ?)", [(n, *named[gid][1]) for n in names])
    if alternate_names.suffix == ".zip":
        with zipfile.ZipFile(alternate_names) as z:
            with z.open("alternateNamesV2.txt") as fh:
                _load_own_names(con, io.TextIOWrapper(fh, encoding="utf-8"), named)
    else:
        with alternate_names.open(encoding="utf-8") as fh:
            _load_own_names(con, fh, named)
    con.executescript("""
        CREATE INDEX place_name ON place (name);
        CREATE INDEX region_name ON region (name);
        CREATE INDEX country_name ON country (name);
        CREATE INDEX province_name ON province (name);
        CREATE INDEX seat_area ON seat (cc, admin1, admin2);
    """)
    con.execute(f"PRAGMA user_version = {_DATA_VERSION}")
    con.commit()
    con.close()
    _db.cache_clear()
    _candidates.cache_clear()
    _resolve.cache_clear()
    _area.cache_clear()
    _towns.cache_clear()
    os.replace(tmp, db_path)


def _load_places(con: sqlite3.Connection, lines, named: dict, languages: dict) -> None:
    """The populated places into their table, those with people or a seat also into `seat`; each province
    (ADM2) under its names, and into `named` for its names in its country's own languages; the population
    of each region of `named` into its codes."""
    batch, seats, provinces = [], [], []
    for line in lines:
        p = line.rstrip("\n").split("\t")
        if len(p) >= 15 and p[0] in named and named[p[0]][0] == "region":
            named[p[0]][1][2] = int(p[14] or 0)
        if len(p) >= 15 and p[6] == "A" and p[7] == "ADM2":
            named[p[0]] = ("province", [p[8], p[10], p[11]], languages.get(p[8], set()))
            provinces += [(n, p[8], p[10], p[11]) for n in {_fold(p[1]), _fold(p[2])} - {""}]
        if len(p) < 15 or p[6] != "P":
            continue
        pop = int(p[14] or 0)
        big = int(pop > 0 or p[7] in _SEATS)
        if big:
            seats.append((p[8], p[10], p[11], float(p[4]), float(p[5])))
        names = {_fold(n) for n in [p[1], p[2], *p[3].split(",")] if n}
        for name in names:
            if name and name.isascii():
                batch.append((int(p[0]), name, float(p[4]), float(p[5]), p[8], p[10], big, pop))
        if len(batch) > 100_000:
            con.executemany("INSERT INTO place VALUES (?, ?, ?, ?, ?, ?, ?, ?)", batch)
            batch = []
    con.executemany("INSERT INTO place VALUES (?, ?, ?, ?, ?, ?, ?, ?)", batch)
    con.executemany("INSERT INTO seat VALUES (?, ?, ?, ?, ?)", seats)
    con.executemany("INSERT INTO province VALUES (?, ?, ?, ?)", provinces)


def _load_own_names(con: sqlite3.Connection, lines, named: dict) -> None:
    """Each country's, region's and province's alternate names in its country's own languages, into its table; a
    country's also in the languages Scout reads, unless a town of `_TOWN_OVER_COUNTRY_POP` people has that name (Spanish
    "Granada" for Grenada is the town in Spain; "Alemania", a town of 9 people in Mexico, is Germany). The places must be loaded first."""
    rows = {"country": set(), "region": set(), "province": set()}
    foreign = set()   # a country's names in the languages Scout reads, not its own
    for line in lines:
        # alternateNameId, geonameid, isolanguage, name, isPreferredName, isShortName, isColloquial, isHistoric…
        p = line.rstrip("\n").split("\t")
        if len(p) < 8 or p[1] not in named or p[6] == "1" or p[7] == "1" or not _fold(p[3]):
            continue
        table, codes, own = named[p[1]]
        language = p[2].split("-")[0]
        if language in own:
            rows[table].add((_fold(p[3]), *codes))
        elif table == "country" and language in _LANGS:
            foreign.add((_fold(p[3]), *codes))
    names = sorted({name for name, *_ in foreign})
    towns = set()
    for i in range(0, len(names), 500):
        chunk = names[i:i + 500]
        towns |= {r[0] for r in con.execute(
            f"SELECT DISTINCT name FROM place WHERE pop >= ? AND name IN ({','.join('?' * len(chunk))})",
            [_TOWN_OVER_COUNTRY_POP, *chunk])}
    rows["country"] |= {row for row in foreign if row[0] not in towns}
    con.executemany("INSERT INTO country VALUES (?, ?, ?)", rows["country"])
    con.executemany("INSERT INTO region VALUES (?, ?, ?, ?)", rows["region"])
    con.executemany("INSERT INTO province VALUES (?, ?, ?, ?)", rows["province"])


def _built_version() -> int:
    """The version of this code that built the place database; 0 when it cannot be read."""
    try:
        con = sqlite3.connect(f"file:{PLACES_DB.as_posix()}?mode=ro", uri=True)
        try:
            return con.execute("PRAGMA user_version").fetchone()[0]
        finally:
            con.close()
    except sqlite3.Error:
        return 0


def update_places(refresh_days: int, timeout: int) -> None:
    """Download the GeoNames files and rebuild the place database when it is missing, older than
    `refresh_days` or built by an older version of this code. A failed refresh keeps the older database
    (with a warning); with none at all it raises RuntimeError."""
    if (PLACES_DB.exists() and time.time() - PLACES_DB.stat().st_mtime < refresh_days * 86400
            and _built_version() == _DATA_VERSION):
        return
    import requests
    folder = PLACES_DB.parent
    try:
        folder.mkdir(parents=True, exist_ok=True)
        print(f"Places: downloading the GeoNames world data (about 625 MB) into {folder} …")
        files = {}
        for name in ("allCountries.zip", "admin1CodesASCII.txt", "countryInfo.txt", "alternateNamesV2.zip"):
            with requests.get(_DUMP_URL + name, stream=True, timeout=timeout) as resp:
                resp.raise_for_status()
                files[name] = folder / name
                with files[name].open("wb") as out:
                    for chunk in resp.iter_content(1 << 20):
                        out.write(chunk)
        print("Places: building the place database (a few minutes) …")
        build_places(files["allCountries.zip"], files["admin1CodesASCII.txt"], files["countryInfo.txt"],
                     files["alternateNamesV2.zip"], PLACES_DB)
        files["allCountries.zip"].unlink()
        files["alternateNamesV2.zip"].unlink()
        print(f"Places: ready ({PLACES_DB.stat().st_size // 1_000_000} MB)")
    except Exception as exc:
        if PLACES_DB.exists():
            print(f"  WARN [places]: refresh failed ({exc}); the older place data is used")
            return
        raise RuntimeError(f"no place data and the GeoNames download failed: {exc}") from exc


# ── reading places ────────────────────────────────────────────────────────────

@lru_cache(maxsize=1)
def _db() -> sqlite3.Connection:
    if not PLACES_DB.exists():
        raise RuntimeError(f"no place data at {PLACES_DB}: scripts/run_jobs.py downloads it")
    return sqlite3.connect(f"file:{PLACES_DB.as_posix()}?mode=ro", uri=True, check_same_thread=False)


def _named(parts: list[str]) -> tuple[set[str], set[tuple[str, str]]]:
    """(countries, regions) named by the parts after the place: {"US"}, {("US", "CA")}."""
    countries, regions = set(), set()
    for part in parts:
        folded = _fold(part)
        countries |= {r[0] for r in _db().execute("SELECT cc FROM country WHERE name = ?", (folded,))}
        regions |= {(r[0], r[1]) for r in _db().execute("SELECT cc, admin1 FROM region WHERE name = ?", (folded,))}
    return countries, regions


@lru_cache(maxsize=4096)
def _candidates(location: str) -> tuple[tuple[float, float], ...]:
    """(latitude, longitude) of each place the location can mean, narrowed by the region and the
    country its other parts name, preferring places with people or a seat ("Freiburg, Germany" is in
    Germany though "Freiburg" is also a Swiss region). Alone, a place whose name is also a country or a
    region means the one with more people: a town elsewhere with more people than it
    ("Charlotte": Charlotte, North Carolina, not the parish in Saint Vincent) is read as a town; else it
    is looked for inside it, among places with people or a seat only ("Madrid", "Zürich", "Luxembourg"):
    "Spain", "España" or "Catalonia" alone find nothing. A filler word glued to the place ("Berlin Office",
    "Paris HQ") is taken out first. Each as (latitude, longitude, country code, 1 when it has
    people or a seat). () for a country, a region or an unknown name."""
    place, *rest = [p.strip() for p in location.split(",")]
    folded = " ".join(_FILLER.sub(" ", _fold(place)).split())
    rows = {r[0]: r[1:] for r in _db().execute(
        "SELECT gid, lat, lon, cc, admin1, big, pop FROM place WHERE name = ?", (folded,))}
    found = list(rows.values())
    countries, regions = _named(rest)
    own = ({(r[0], None, r[1]) for r in _db().execute("SELECT cc, pop FROM country WHERE name = ?", (folded,))}
           | set(_db().execute("SELECT cc, admin1, pop FROM region WHERE name = ?", (folded,))))
    if own and not (countries or regions):
        def within(r):
            return any(r[2] == cc and admin1 in (None, r[3]) for cc, admin1, _ in own)
        people = max(pop for _, _, pop in own)
        if not any(r[5] > people and not within(r) for r in found):
            found = [r for r in found if r[4] and within(r)]
    if countries or regions:
        found = [r for r in found if (r[2], r[3]) in regions] or [r for r in found if r[2] in countries]
    big = [r for r in found if r[4]]
    return tuple((r[0], r[1], r[2], r[4]) for r in (big or found))


def city_name(location: str) -> str:
    """The city part of a profile location: "Barcelona, Spain" → "Barcelona"."""
    return (location or "").split(",")[0].strip()


def country_name(location: str) -> str:
    """The country part of a profile location: "San Diego, California, United States" → "United States"."""
    return (location or "").split(",")[-1].strip()


def _cities(profile: dict | None) -> list[str]:
    return [str(loc).strip() for loc in ((profile or {}).get("locations") or [])
            if str(loc).strip() and str(loc).strip().lower() != "remote"]


def _point(loc: str) -> tuple[tuple[float, float, str] | None, str]:
    """(latitude, longitude, country code) of the city, and ""; (None, why) when it is unknown or names several
    places."""
    place, *rest = [p.strip() for p in loc.split(",")]
    countries, regions = _named(rest)
    rows = {r[0]: r[1:] for r in _db().execute(
        "SELECT gid, lat, lon, cc, admin1, pop FROM place WHERE name = ? AND big = 1", (_fold(place),))}
    found = sorted((r for r in rows.values()
                    if (not regions or (r[2], r[3]) in regions) and (not countries or r[2] in countries)),
                   key=lambda r: -r[4])
    if found and all(_km(r[:2], found[0][:2]) <= _SAME_PLACE_KM for r in found):
        found = found[:1]
    if not found or any(_named([p]) == (set(), set()) for p in rest):
        return None, "is not a known place"
    if len(found) > 1:
        return None, f"names {len(found)} places"
    return found[0][:3], ""


@lru_cache(maxsize=32)
def _resolve(locations: tuple[str, ...]) -> tuple[tuple[float, float, str], ...]:
    """(latitude, longitude, country code) of each city."""
    points = []
    for loc in locations:
        point, why = _point(loc)
        if point is None:
            raise ValueError(f'profile city "{loc}" {why}: write it as "City, Country", or '
                             f'"City, State or region, Country" (e.g. "San Diego, California, United States")')
        points.append(point)
    return tuple(points)


def without_unknown_cities(profile: dict) -> tuple[dict, list[str]]:
    """`profile` without its cities that are unknown or name several places, and those cities."""
    unknown = [loc for loc in _cities(profile) if _point(loc)[0] is None]
    if not unknown:
        return profile, []
    return {**profile, "locations": [loc for loc in profile["locations"] if str(loc).strip() not in unknown]}, unknown


def profile_cities(profile: dict | None) -> list[tuple[float, float]]:
    """(latitude, longitude) of each of the profile's cities ("Remote" left out). Raises ValueError
    when a city is unknown or names several places."""
    return [p[:2] for p in _resolve(tuple(_cities(profile)))]


def profile_country(profile: dict | None) -> str | None:
    """Country code of the profile's first city (Barcelona, Spain → "ES"); None with no city."""
    points = _resolve(tuple(_cities(profile)[:1]))
    return points[0][2] if points else None


def _regions_of(country: str) -> list[str]:
    return [name for name, (countries, _) in _REGIONS.items() if country in countries]


def residence(profile: dict | None) -> str:
    """What the run prints about where the person lives and the remote jobs that reach them."""
    country = profile_country(profile)
    if not country:
        return "no city; remote jobs kept from every country"
    city = _cities(profile)[0]
    reach = [city.rsplit(",", 1)[-1].strip(), *_regions_of(country)]
    return f"lives in {city}; remote jobs kept when open to {', '.join(reach)} or worldwide"


def remote_countries(profile: dict | None, settings: dict) -> list[str]:
    """The other countries whose remote jobs the profile takes: settings.yaml `remote_countries` of each
    of the profile's languages."""
    listed = settings.get("remote_countries") or {}
    return [c for lang in (profile or {}).get("languages") or [] for c in listed.get(lang) or []]


def city_countries(profile: dict | None) -> list[tuple[str, str]]:
    """(city name, country code) of each of the profile's cities: ("Barcelona", "ES")."""
    cities = _cities(profile)
    return [(city_name(loc), point[2]) for loc, point in zip(cities, _resolve(tuple(cities)))]


def remote_country_codes(profile: dict | None, settings: dict) -> list[str]:
    """Codes of the countries of the profile's `remote_countries` ("Belgium" → "BE"); each once."""
    return list(dict.fromkeys(cc for name in remote_countries(profile, settings) for cc in sorted(_named([name])[0])))


def reach_countries(profile: dict | None, settings: dict) -> list[str]:
    """Codes of the countries a search for the profile's jobs covers: the country of each of its cities,
    then each country of its `remote_countries`; each once."""
    return list(dict.fromkeys([cc for _, cc in city_countries(profile)] + remote_country_codes(profile, settings)))


def provinces_within_reach(profile: dict | None, provinces: dict[str, list[str]], country: str) -> list[str]:
    """Keys of the site's `provinces` (key → its names, "Vizcaya", "Bizkaia") in `country` that hold a place with
    people or a seat within the profile's `nearby_km` of one of its cities, nearest first: ["9"] for Barcelona,
    Spain. [] when no city is in `country`."""
    radius = (profile or {}).get("nearby_km", DEFAULT_NEARBY_KM)
    nearest: dict[tuple[str, str], float] = {}
    for lat, lon, cc in _resolve(tuple(_cities(profile))):
        if cc != country:
            continue
        span = radius / 111 + 0.01   # degrees of latitude covering the radius
        for admin1, admin2, plat, plon in _db().execute(
                "SELECT admin1, admin2, lat, lon FROM seat WHERE cc = ? AND admin2 != '' AND lat BETWEEN ? AND ?",
                (cc, lat - span, lat + span)):
            km = _km((lat, lon), (plat, plon))
            if km <= radius and km < nearest.get((admin1, admin2), math.inf):
                nearest[(admin1, admin2)] = km
    names: dict[tuple[str, str], set[str]] = {}
    for name, admin1, admin2 in _db().execute("SELECT name, admin1, admin2 FROM province WHERE cc = ?", (country,)):
        names.setdefault((admin1, admin2), set()).add(name)
    found = {}
    for key, own in provinces.items():
        areas = [area for area in nearest if names.get(area, set()) & {_fold(n) for n in own}]
        if areas:
            found[key] = min(nearest[area] for area in areas)
    return sorted(found, key=found.get)


def _countries_named(text: str, in_title: bool = False) -> set[str] | None:
    """Countries a location or title names ("Remote: CA, US" → {"CA", "US"}); None when it names the
    whole world. Each part is read whole: "Sales Manager Germany" names nothing, and a country whose own
    name holds "and" ("Bosnia and Herzegovina") is read as one country before being cut at "and"; "Spain
    and Portugal" is not a country whole, so it is still cut into two. A two-letter code next to a place
    name that is not a country or a region is a state ("Charlotte, NC"), not a country. In a title, codes
    are the job's words ("AI/ML Engineer", "(gn)"): only US, USA and UK count."""
    named, codes, other_name = set(), set(), False
    for outer in _PART_SPLIT_KEEP_AND.split(_fold(text)):
        whole = " ".join(_FILLER_NO_THE.sub(" ", outer).split())
        is_country = bool(whole) and bool(_db().execute("SELECT 1 FROM country WHERE name = ?", (whole,)).fetchone())
        parts = [whole] if is_country else _AND_SPLIT.split(outer)
        for part in parts:
            if not is_country:
                part = " ".join(_FILLER.sub(" ", part).split())
            if not part:
                continue
            if part in _WORLD:
                return None
            if part in _COUNTRY_ALIASES:
                named.add(_COUNTRY_ALIASES[part])
                continue
            region = [countries for countries, names in _REGIONS.values() if part in names]
            if region:
                named |= region[0]
                continue
            if in_title and len(part) <= 3:
                continue
            found = {r[0] for r in _db().execute("SELECT cc FROM country WHERE name = ?", (part,))}
            if len(part) == 2:
                codes |= found
            else:
                named |= found
                other_name = other_name or not found
    return named if other_name else named | codes


def remote_open_to(job: dict, profile: dict | None, also: list[str] = (), place_is_residence: bool = False) -> bool | None:
    """For a remote job: True when its location or title names the profile's country, one of the countries
    `also` (remote_countries), a region containing one of them or the whole world, or its place is within
    reach of the profile's cities; False when it names only other countries or regions ("Remote – US only").
    A location naming countries decides alone; the title counts when the location names none
    ("Sales Engineer (EMEA)" in "Ireland; United Kingdom": False);
    when it names no country (a city, nothing), its description's limits decide (description_open_to); None when
    the profile has no city. False, whatever its location names out of reach, when its description requires living in a town,
    province or region far from the profile's cities (must_live_near). `place_is_residence` (the job's
    place is where the person must live): a location that names no country but places with people or a seat, or
    only places without them, decides before the title: True when one of them is in those countries ("Remote ·
    Valencia"), False when none is ("Remote · Manchester": England and New Hampshire; "Remote · Llay, Wrexham": a
    place in GB with no people; "Sales Manager - EMEA" in "Remote · London")."""
    country = profile_country(profile)
    if not country:
        return None
    if within_reach(job.get("location"), profile):
        return True
    if must_live_near(job.get("description"), profile) is False:
        return False
    named = _countries_named(job.get("location") or "")
    if named is None:
        return True
    if not named and place_is_residence:
        named = _place_countries(job.get("location"))
    if not named:
        named = _countries_named(job.get("title") or "", in_title=True)
        if named is None:
            return True
    if not named:
        return description_open_to(job.get("description"), profile, also)
    return bool(named & ({country} | _named(list(also))[0]))


def _limit_countries(text: str, kind: str) -> set[str] | None:
    """Countries and regions the description's `kind` phrases (_LIMITS: "lives" or "permit") name ("must live in the
    US" → {"US"}); None when one names the whole world. The countries after a `before` phrase are the most of its
    next 1 to 8 words, in its sentence or bracket, that name one ("the United States to apply" → "the united
    states"); the countries before an `after` phrase are its last 1 to 4 words that name one ("open to US residents
    only" → "us"). Codes are read as in a title (only US, USA, UK: "is", "can", "and" are words); countries after
    "outside" or "except" (_LIMIT_EXCEPT) are no limit."""
    text = re.sub(r"-(?=based\b)", " ", _fold(text))
    named = set()
    for match in _LIMIT_BEFORE[kind].finditer(text):
        rest = text[match.end():]
        words = rest[:(_LIMIT_END.search(rest) or re.search(r"$", rest)).start()].split()
        for size in range(min(8, len(words)), 0, -1):
            found = _countries_named(" ".join(words[:size]), in_title=True)
            if found is None:
                return None
            if found:
                if not _LIMIT_EXCEPT.search(" ".join(words[:size])):
                    named |= found
                break
    for match in _LIMIT_AFTER[kind].finditer(text):
        words = re.split(r"[;!?\n()]|\.(?=\s)", text[:match.start()])[-1].split()
        for size in range(1, min(4, len(words)) + 1):
            found = _countries_named(" ".join(words[-size:]), in_title=True)
            if found is None:
                return None
            if found:
                if not _LIMIT_EXCEPT.search(" ".join(words[-size - 2:-size])):
                    named |= found
                break
    return named


def description_open_to(description: str | None, profile: dict | None, also: list[str] = ()) -> bool | None:
    """For a remote job whose location and title name no country: True when its description's limits are open to the
    profile, False when one is not, None when it states none. A limit to where the person lives ("must live in the
    US", "US residents only") is open when it names the profile's country, one of the countries `also`
    (remote_countries) or a region containing one of them; a limit to where the person may work ("authorized to
    work in the US") also when it names one of the profile's `work_permits` ("United States"). A limit naming the
    whole world is open; a country named outside these phrases ("our office in New York") is no limit."""
    country = profile_country(profile)
    if not country or not description:
        return None
    home = {country} | _named(list(also))[0]
    may_work = home | _named(list((profile or {}).get("work_permits") or []))[0]
    verdicts = []
    for kind, open_to in (("lives", home), ("permit", may_work)):
        named = _limit_countries(description, kind)
        if named is None:
            verdicts.append(True)
        elif named:
            verdicts.append(bool(named & open_to))
    return all(verdicts) if verdicts else None


def _hyphenated(name: str) -> str:
    """A region's name written with the hyphens it has ("Castilla la Mancha" → "castilla-la mancha"); else unchanged."""
    row = _db().execute("SELECT name FROM region WHERE name LIKE '%-%' AND replace(name, '-', ' ') = ?",
                        (_fold(name),)).fetchone()
    return row[0] if row else name


def _named_places(text: str) -> tuple[list[tuple[float, float]], bool, str]:
    """The places with people or a seat that a list right after "must live in" names ("Barcelona o Madrid, España"), each
    a capitalised name read whole; True when it also names a country, a region of the world or a place not found, which
    keeps the job; the text after the list."""
    points, unclear, start, after_comma = [], False, 0, False
    while start <= len(text):
        cut = _LIST_SPLIT.search(text, start)
        part = text[start:cut.start() if cut else len(text)]
        words = part.split()
        lead = 0
        while lead < len(words) and _fold(words[lead]) in _BEFORE_PLACE and not (
                words[lead][0].isupper() and _places(_fold(" ".join(words[lead:])))):
            lead += 1
        run = lead   # the end of the name: its last capitalised word
        for i in range(lead, len(words)):
            if words[i][0].isupper():
                run = i + 1
            elif _fold(words[i]) not in _BEFORE_PLACE | {"i"}:
                break
        if run > lead and words[lead][0].isupper():
            name = words[lead:run]
            while len(name) > 1 and _fold(name[-1]) in _AFTER_PLACE:
                name.pop()
            full = " ".join(name).strip(".:'\"")
            countries = _countries_named(full)
            if countries is None or countries or len(full) <= 3 or _fold(full) in _COMPASS:
                unclear = unclear or not (after_comma and points)   # "Madrid, España": where Madrid is
            else:
                found = [p[:2] for p in _places(full) or _places(_hyphenated(full)) if p[3]]
                points += found
                unclear = unclear or not found
            if run < len(words):
                return points, unclear, " ".join(words[run:]) + text[cut.start() if cut else len(text):]
        elif words[lead:]:
            return points, unclear, text[start:]
        if not cut:
            break
        start, after_comma = cut.end(), "," in cut[0]
    return points, unclear, ""


def must_live_near(description: str | None, profile: dict | None) -> bool | None:
    """For a remote job: False when its description requires living in towns, provinces or regions ("Imprescindible
    residir en la Comunidad de Madrid", "must live in Boston") all farther than the profile's `nearby_km` from its
    cities, True when one is within it or holds one of them, None when it requires none, or the profile has no city.
    A wish ("valorable", "no imprescindible"), a care home ("residencia en Madrid para mayores"), a list that
    also names a country or a place not found, and a time zone are no requirement."""
    cities = profile_cities(profile)
    if not cities or not description:
        return None
    text = unicodedata.normalize("NFKD", description.replace("’", "'"))
    text = re.sub(r"[*_\\]", "", "".join(c for c in text if not unicodedata.combining(c)))
    radius = (profile or {}).get("nearby_km", DEFAULT_NEARBY_KM)
    care_home = bool(_CARE_HOME.search(text))
    verdict = None
    for match in _LIVE_IN.finditer(text):
        before = re.split(r"[.;!?\n(,]", text[:match.start()])[-1]
        if match["bare"] and (care_home or _A_HOME.search(before)):
            continue
        rest = text[match.end():]
        end = _LIMIT_END.search(rest)
        sentence = rest[:end.start()] if end else rest
        if _TIME_ZONE.search(sentence):
            continue
        points, unclear, after = _named_places(sentence.strip())
        if not points:
            continue
        starts = match[0].lower().startswith("residir") and not re.search(r"\w", before)
        if match["weak"] and not starts and not _REQUIRED.search(after):
            continue
        # The words around the places, the bracket after them and the heading of their list say when they are a wish.
        bracket = re.match(r"[\s.]*\(([^)]*)\)", rest[len(sentence):])
        heading = re.findall(r"^(.*):[ \t]*$", text[:match.start()][-600:], re.M)
        around = [" ".join(before.split()[-6:]) + " " + match[0], " ".join(_LIST_SPLIT.split(after)[0].split()[:5]),
                  bracket[1] if bracket else "", heading[-1] if heading else ""]
        if any(_WISH.search(words) for words in around):
            continue
        if any(_km(p, c) <= radius for p in points for c in cities):
            return True
        if not unclear:
            verdict = False
    return verdict


def _place_countries(location: str | None) -> set[str]:
    """Countries of the places with people or a seat a location names, else of its places without them, its
    words like "remote", "only" or "based" left out ("Remote · Manchester" → {"GB", "US"}, "Llay, Wrexham" →
    {"GB"}); empty when it names none."""
    parts = (" ".join(_FILLER.sub(" ", part).split()) for part in _PART_SPLIT.split(_fold(location)))
    text = ", ".join(part for part in parts if part)
    found = _places(text) if text else ()
    return {p[2] for p in found if p[3]} or {p[2] for p in found}


def place_countries(location: str | None) -> set[str] | None:
    """Countries a job's location names, as countries or regions or by its places ("Remote, Canada" → {"CA"});
    None when it names the whole world ("Worldwide"); empty when it names none ("Remote")."""
    if not location:
        return set()
    named = _countries_named(location)
    return None if named is None else named | _place_countries(location)


def outside_country(location: str | None, profile: dict | None) -> bool:
    """True when the location names countries or regions ("United Arab Emirates", "Brussels Region,
    Belgium"), none of them the profile's country."""
    country = profile_country(profile)
    named = _countries_named(location or "")
    return bool(country and named and country not in named)


def with_country(place: str | None, country: str | None) -> str | None:
    """A place written with the country a site gives it ("Kyiv" + "Ukraine" → "Kyiv, Ukraine"); unchanged when
    it already names a country, a region or the whole world ("Remote (US)", "Paris, France; Barcelona, Spain")."""
    if place and country and _countries_named(place) == set():
        return f"{place}, {country}"
    return place


def _km(a: tuple[float, float], b: tuple[float, float]) -> float:
    lat1, lon1, lat2, lon2 = map(math.radians, (*a, *b))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(h))


def _found(text: str) -> tuple[tuple[float, float], ...]:
    """The places a location can mean; an area name not found is read as its place
    ("Greater Barcelona Metropolitan Area" → Barcelona); "Sta." not found is read as "Santa"."""
    found = _candidates(text)
    if not found and _SANTA.search(text):
        found = _candidates(_SANTA.sub("Santa ", text))
    if not found:
        place, *rest = text.split(",")
        area = _AREA.sub("", place.strip())
        if area and area != place.strip():
            found = _candidates(",".join([area, *rest]))
    return found


@lru_cache(maxsize=1024)
def _area(text: str) -> tuple[tuple[float, float, str, int], ...]:
    """(latitude, longitude, country code, 1) of each place with people or a seat inside the regions and provinces the
    location's first part names ("Asturias", "Bizkaia, Spain"), or names by its ISO 3166-2 code in a country its other
    parts name ("GA, Spain": Galicia, not Gabon; _iso_areas), narrowed by the countries its other parts name. () for a country, a code made of digits, a name that is neither a region nor a province, or other
    parts that are not all countries ("Paris, Berlin, Milan, Barcelona" lists cities: not the province of
    Paris); () with data built by an older version (kept when its refresh failed), which has no provinces."""
    place, *rest = [p.strip() for p in text.split(",")]
    folded = _fold(place)
    if any(not _named([part])[0] for part in rest):
        return ()
    if not _db().execute("SELECT 1 FROM sqlite_master WHERE name = 'province'").fetchone():
        return ()
    countries = _named(rest)[0]
    areas = _iso_areas(place, countries) if re.fullmatch(r"[A-Z]{1,3}", place) else set()
    if not areas:
        if (not folded or folded.isdigit()
                or _db().execute("SELECT 1 FROM country WHERE name = ?", (folded,)).fetchone()):
            return ()
        areas = ({(cc, admin1, None) for cc, admin1 in _db().execute("SELECT cc, admin1 FROM region WHERE name = ?",
                                                                     (folded,))}
                 | set(_db().execute("SELECT cc, admin1, admin2 FROM province WHERE name = ?", (folded,))))
    points = []
    for cc, admin1, admin2 in areas:
        if countries and cc not in countries:
            continue
        if admin2 is None:
            points += _db().execute("SELECT lat, lon, cc, 1 FROM seat WHERE cc = ? AND admin1 = ?",
                                    (cc, admin1)).fetchall()
        else:
            points += _db().execute("SELECT lat, lon, cc, 1 FROM seat WHERE cc = ? AND admin1 = ? AND admin2 = ?",
                                    (cc, admin1, admin2)).fetchall()
    return tuple(points)


def _iso_areas(code: str, countries: set[str]) -> set[tuple[str, str, str | None]]:
    """(country, admin1, admin2 or None) of the region or province whose ISO 3166-2 code is `code` in one of
    `countries` ("GA" in {"ES"}: Galicia, as Indeed writes it), found by the names the ISO list (pycountry) gives it
    ("Catalunya [Cataluña]"; "Valenciana, Comunidad" also as "Comunidad Valenciana")."""
    import pycountry

    areas = set()
    for cc in countries:
        area = pycountry.subdivisions.get(code=f"{cc}-{code}")
        names = set()
        for name in re.split(r"\s*[\[\]/]\s*", area.name) if area else []:
            parts = [part.strip() for part in name.split(",")]
            names |= {*parts, " ".join(parts[::-1])}
        for name in names:
            folded = _fold(name)
            areas |= {(cc, admin1, None) for (admin1,) in _db().execute(
                "SELECT admin1 FROM region WHERE name = ? AND cc = ?", (folded, cc))}
            areas |= set(_db().execute("SELECT cc, admin1, admin2 FROM province WHERE name = ? AND cc = ?", (folded, cc)))
    return areas


def _places(text: str) -> tuple[tuple[float, float, str, int], ...]:
    """The places a location can mean, as `_candidates` gives them: an area name not found is read as its
    place; a place not found that holds " - " is read from each side of it ("Bruxelles - Saint-Gilles,
    Bruxelles", "Madrid - Barcelona", "Madrid - Bizkaia"); a region or a province, also by its ISO 3166-2 code
    ("MD, Spain"), is read as its places with people or a seat (`_area`); a place not found before a region and a
    country is read as that region ("Centro-Madrid, MD, Spain"); a place not found is read again without a leading
    "anywhere in" or "all" ("Anywhere in Québec"). () when the place is not found (a country, an unknown name)."""
    found = _found(text)
    if not found and " - " in text:
        found = tuple(p for side in text.split(" - ") if side.strip()
                      for p in _found(side.strip()) or _area(side.strip()))
    found = found or _area(text)
    if not found and text.count(",") >= 2:
        found = _area(text.split(",", 1)[1].strip())
    if not found and _WHOLE.match(text):
        return _places(_WHOLE.sub("", text))
    return found


def _no_place(text: str) -> bool:
    """True when the text holds only filler and work-mode words ("Remote", "Flexible / Remote"): it names no place."""
    return not _PART_SPLIT.sub(" ", _WORK_MODE.sub(" ", _FILLER.sub(" ", _fold(text)))).strip()


def _place_texts(location: str | None) -> list[str]:
    """Each place of a job's location ("Paris, France; Lyon, France"), "(hybrid)" and the like left out; none for work-mode
    words only ("Remote")."""
    texts = (" ".join(part.replace(")", "(").split("(")[::2]).strip() for part in (location or "").split(";"))
    return [text for text in texts if text and not _no_place(text)]


def _job_places(location: str | None) -> tuple[tuple[float, float, str, int], ...]:
    """The places a job's location names (`_places`), each of a list ("Paris, France; Lyon, France")
    read on its own, "(hybrid)" and the like ignored; () when it names none ("Remote", a country)."""
    return tuple(p for text in _place_texts(location) for p in _places(text))


def same_place(a: str | None, b: str | None) -> bool | None:
    """True when two job locations name one place: a place of one within _SAME_PLACE_KM of a place of the other;
    False when both name places and none is ("Lyon" and "Metz"); None when one names none ("Remote", "Spain")."""
    places_a, places_b = _job_places(a), _job_places(b)
    if not (places_a and places_b):
        return None
    return any(_km(p[:2], q[:2]) <= _SAME_PLACE_KM for p in places_a for q in places_b)


def has_place(location: str | None) -> bool:
    """True when a job's location names a place (_job_places): a city, a region or a province ("GA, Spain"), not only
    a country or "Remote"."""
    return bool(_job_places(location))


def says_remote(location: str | None) -> bool:
    """True when the location says the job is remote or open to the whole world ("Remote", "Remote, Spain",
    "Worldwide")."""
    return bool(_REMOTE.search(_fold(location)) or _WORLD_RE.search(_fold(location)))


def remote_only(location: str | None) -> bool:
    """True when the location says only that the job is remote ("Remote", "Flexible / Remote", "Worldwide")."""
    return says_remote(location) and _no_place(location or "")


def names_town(location: str | None) -> bool:
    """True when a job's location names a town, not only a region or a province ("CT, Spain"), a country or an unknown
    name; one of a list ("CT, Spain; Barcelona") is enough."""
    return any(_found(side.strip()) for text in _place_texts(location) for side in (text, *text.split(" - "))
               if side.strip())


@lru_cache(maxsize=65536)
def _towns(name: str, country: str) -> tuple[tuple[float, float], ...]:
    """(latitude, longitude) of each place of the country with people or a seat that has this folded name."""
    return tuple(_db().execute("SELECT lat, lon FROM place WHERE name = ? AND cc = ? AND big = 1", (name, country)))


def town_km(name: str, profile: dict | None) -> float | None:
    """Distance from a town of the profile's country to the nearest of the profile's cities, the nearest town counting
    when several have the name; None when none has it."""
    towns = _towns(_fold(name), profile_country(profile) or "")
    return min((_km(t, c) for t in towns for c in profile_cities(profile)), default=None)


def starts_near_town(name: str, profile: dict | None) -> bool:
    """True when the name is the first words of a longer name of a town of the profile's country, with people or a seat,
    within its `nearby_km` ("La Roca": La Roca del Vallès)."""
    folded = _fold(name)
    towns = _db().execute("SELECT lat, lon FROM place WHERE name > ? AND name < ? AND cc = ? AND big = 1",
                          (f"{folded} ", f"{folded}!", profile_country(profile) or ""))     # "!" comes just after " "
    radius = (profile or {}).get("nearby_km", DEFAULT_NEARBY_KM)
    return any(_km(t, c) <= radius for t in towns for c in profile_cities(profile))


def distance_km(location: str | None, cities: list[tuple[float, float]]) -> float | None:
    """Distance from the job's place (`_places`) to the nearest of the cities; None when the place is not
    found or there is no city. "(hybrid)" and the like are ignored; a text of work-mode words only ("Remote",
    "Flexible / Remote") names no place."""
    found = _job_places(location)
    if not cities or not found:
        return None
    return min(_km(p[:2], c) for p in found for c in cities)


def within_reach(location: str | None, profile: dict | None) -> bool | None:
    """True when the job's place is within the profile's `nearby_km` of one of its cities, False when
    farther, None when the place is not found. A location listing several places ("Madrid, Spain; Barcelona,
    Spain") is True when one of them is, False when each is found and farther, else None."""
    if ";" in (location or ""):
        each = [within_reach(part, profile) for part in location.split(";") if part.strip()]
        if True in each:
            return True
        return False if each and None not in each else None
    km = distance_km(location, profile_cities(profile))
    if km is None:
        return None
    return km <= (profile or {}).get("nearby_km", DEFAULT_NEARBY_KM)
