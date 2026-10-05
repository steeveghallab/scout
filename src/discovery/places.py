"""Where a job is, measured from the profile's cities, with GeoNames world data (download.geonames.org,
free, CC BY 4.0) kept offline in `cache/places/places.sqlite`: every populated place, every state or
region, every country. `update_places` rebuilds it every `places.refresh_days`.

A location is read as "Place, Region, Country": the first part is the place, the other parts may name
its state or region ("CA", "Catalonia") and its country ("Spain", "ES", "ESP"); they narrow the places
that share the name. A profile city must then name one place with people or an administrative seat,
else the run stops and asks for the region or country ("San Diego, California, United States"), never
guesses. A job's place shared by several places is the one closest to the profile's cities. A job's
place that is a country, a region or an unknown name ("Greater Munich Metropolitan Area") is not found.
"""

import io
import math
import os
import sqlite3
import time
import unicodedata
import zipfile
from functools import lru_cache
from pathlib import Path

PLACES_DB = Path(os.environ.get("SCOUT_PLACES_DB")
                 or Path(__file__).resolve().parents[2] / "cache" / "places" / "places.sqlite")
DEFAULT_NEARBY_KM = 30
_DUMP_URL = "https://download.geonames.org/export/dump/"
# Feature codes of a place that is an administrative seat (capital, region seat…): never a hamlet.
_SEATS = {"PPLC", "PPLA", "PPLA2", "PPLA3", "PPLA4", "PPLA5", "PPLG"}
# Places of one name this close to each other are one place (London and the City of London).
_SAME_PLACE_KM = 5


def _fold(text: str | None) -> str:
    """Lowercase, accents removed, curly apostrophe made straight ("Fiorenzuola d’Arda" →
    "fiorenzuola d'arda")."""
    decomposed = unicodedata.normalize("NFKD", (text or "").replace("’", "'"))
    return " ".join("".join(c for c in decomposed if not unicodedata.combining(c)).lower().split())


# ── building the data ─────────────────────────────────────────────────────────

def build_places(all_countries: Path, admin1: Path, countries: Path, db_path: Path) -> None:
    """Build the place database from the three GeoNames files (allCountries.zip or its .txt,
    admin1CodesASCII.txt, countryInfo.txt). Only populated places (feature class P) are kept, each under
    its name and its other names written in Latin letters."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = db_path.with_suffix(".building")
    tmp.unlink(missing_ok=True)
    con = sqlite3.connect(tmp)
    con.executescript("""
        CREATE TABLE place (gid INTEGER, name TEXT, lat REAL, lon REAL, cc TEXT, admin1 TEXT, big INTEGER, pop INTEGER);
        CREATE TABLE region (name TEXT, cc TEXT, admin1 TEXT);
        CREATE TABLE country (name TEXT, cc TEXT);
    """)
    if all_countries.suffix == ".zip":
        with zipfile.ZipFile(all_countries) as z:
            with z.open(z.namelist()[0]) as fh:
                _load_places(con, io.TextIOWrapper(fh, encoding="utf-8"))
    else:
        with all_countries.open(encoding="utf-8") as fh:
            _load_places(con, fh)
    for line in admin1.read_text(encoding="utf-8").splitlines():
        key, name, ascii_name, *_ = line.split("\t") + ["", "", ""]
        cc, _, code = key.partition(".")
        for n in {_fold(name), _fold(ascii_name), _fold(code)} - {""}:
            con.execute("INSERT INTO region VALUES (?, ?, ?)", (n, cc, code))
    for line in countries.read_text(encoding="utf-8").splitlines():
        if line.startswith("#") or not line.strip():
            continue
        cols = line.split("\t")
        for n in {_fold(cols[0]), _fold(cols[1]), _fold(cols[4])} - {""}:
            con.execute("INSERT INTO country VALUES (?, ?)", (n, cols[0]))
    con.executescript("""
        CREATE INDEX place_name ON place (name);
        CREATE INDEX region_name ON region (name);
        CREATE INDEX country_name ON country (name);
    """)
    con.commit()
    con.close()
    _db.cache_clear()
    _candidates.cache_clear()
    _resolve.cache_clear()
    os.replace(tmp, db_path)


def _load_places(con: sqlite3.Connection, lines) -> None:
    batch = []
    for line in lines:
        p = line.rstrip("\n").split("\t")
        if len(p) < 15 or p[6] != "P":
            continue
        pop = int(p[14] or 0)
        big = int(pop > 0 or p[7] in _SEATS)
        names = {_fold(n) for n in [p[1], p[2], *p[3].split(",")] if n}
        for name in names:
            if name and name.isascii():
                batch.append((int(p[0]), name, float(p[4]), float(p[5]), p[8], p[10], big, pop))
        if len(batch) > 100_000:
            con.executemany("INSERT INTO place VALUES (?, ?, ?, ?, ?, ?, ?, ?)", batch)
            batch = []
    con.executemany("INSERT INTO place VALUES (?, ?, ?, ?, ?, ?, ?, ?)", batch)


def update_places(refresh_days: int, timeout: int) -> None:
    """Download the GeoNames files and rebuild the place database when it is missing or older than
    `refresh_days`. A failed refresh keeps the older database (with a warning); with none at all it
    raises RuntimeError."""
    if PLACES_DB.exists() and time.time() - PLACES_DB.stat().st_mtime < refresh_days * 86400:
        return
    import requests
    folder = PLACES_DB.parent
    try:
        folder.mkdir(parents=True, exist_ok=True)
        print(f"Places: downloading the GeoNames world data (about 420 MB) into {folder} …")
        files = {}
        for name in ("allCountries.zip", "admin1CodesASCII.txt", "countryInfo.txt"):
            with requests.get(_DUMP_URL + name, stream=True, timeout=timeout) as resp:
                resp.raise_for_status()
                files[name] = folder / name
                with files[name].open("wb") as out:
                    for chunk in resp.iter_content(1 << 20):
                        out.write(chunk)
        print("Places: building the place database (a few minutes) …")
        build_places(files["allCountries.zip"], files["admin1CodesASCII.txt"], files["countryInfo.txt"], PLACES_DB)
        files["allCountries.zip"].unlink()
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
    country its other parts name, preferring places with people or a seat. A place whose name is also
    a country or a region ("Madrid", "Zürich", "Luxembourg") is looked for inside it: "Spain" or
    "Catalonia" alone find nothing. () for a country, a region or an unknown name."""
    place, *rest = [p.strip() for p in location.split(",")]
    rows = {r[0]: r[1:] for r in _db().execute(
        "SELECT gid, lat, lon, cc, admin1, big FROM place WHERE name = ?", (_fold(place),))}
    found = list(rows.values())
    own_countries, own_regions = _named([place])
    if own_countries or own_regions:
        found = [r for r in found if r[2] in own_countries or (r[2], r[3]) in own_regions]
    countries, regions = _named(rest)
    if countries or regions:
        found = [r for r in found if (r[2], r[3]) in regions] or [r for r in found if r[2] in countries]
    big = [r for r in found if r[4]]
    return tuple((r[0], r[1]) for r in (big or found))


def city_name(location: str) -> str:
    """The city part of a profile location: "Barcelona, Spain" → "Barcelona"."""
    return (location or "").split(",")[0].strip()


def _cities(profile: dict | None) -> list[str]:
    return [str(loc).strip() for loc in ((profile or {}).get("locations") or [])
            if str(loc).strip() and str(loc).strip().lower() != "remote"]


@lru_cache(maxsize=32)
def _resolve(locations: tuple[str, ...]) -> tuple[tuple[float, float], ...]:
    points = []
    for loc in locations:
        place, *rest = [p.strip() for p in loc.split(",")]
        countries, regions = _named(rest)
        rows = {r[0]: r[1:] for r in _db().execute(
            "SELECT gid, lat, lon, cc, admin1, pop FROM place WHERE name = ? AND big = 1", (_fold(place),))}
        found = sorted((r for r in rows.values()
                        if (not regions or (r[2], r[3]) in regions) and (not countries or r[2] in countries)),
                       key=lambda r: -r[4])
        if found and all(_km(r[:2], found[0][:2]) <= _SAME_PLACE_KM for r in found):
            found = found[:1]
        unknown_part = any(_named([p]) == (set(), set()) for p in rest)
        if len(found) != 1 or unknown_part:
            why = ("is not a known place" if not found or unknown_part
                   else f"names {len(found)} places")
            raise ValueError(f'profile city "{loc}" {why}: write it as "City, Country", or '
                             f'"City, State or region, Country" (e.g. "San Diego, California, United States") '
                             f'in config/profiles.yaml')
        points.append(found[0][:2])
    return tuple(points)


def profile_cities(profile: dict | None) -> list[tuple[float, float]]:
    """(latitude, longitude) of each of the profile's cities ("Remote" left out). Raises ValueError
    when a city is unknown or names several places."""
    return list(_resolve(tuple(_cities(profile))))


def _km(a: tuple[float, float], b: tuple[float, float]) -> float:
    lat1, lon1, lat2, lon2 = map(math.radians, (*a, *b))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(h))


def distance_km(location: str | None, cities: list[tuple[float, float]]) -> float | None:
    """Distance from the job's place to the nearest of the cities; None when the place is not found
    (a country, a region, an unknown name) or there is no city. "(hybrid)" and the like are ignored."""
    text = " ".join(part for part in (location or "").replace(")", "(").split("(")[::2]).strip()
    if not cities or not text:
        return None
    found = _candidates(text)
    if not found:
        return None
    return min(_km(p, c) for p in found for c in cities)


def within_reach(location: str | None, profile: dict | None) -> bool | None:
    """True when the job's place is within the profile's `nearby_km` of one of its cities, False when
    farther, None when the place is not found."""
    km = distance_km(location, profile_cities(profile))
    if km is None:
        return None
    return km <= (profile or {}).get("nearby_km", DEFAULT_NEARBY_KM)
