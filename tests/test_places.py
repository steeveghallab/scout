import os
import shutil
import time

import pytest

from conftest import with_settings
from discovery import places
from discovery.places import (city_name, distance_km, profile_cities, provinces_within_reach, residence,
                              without_unknown_cities)
from discovery.sources.passive.indeed_es import IndeedEsSource
from discovery.sources.passive.indeed_fr import IndeedFrSource
from discovery.sources.passive.jobup_ch import JobupChSource
from discovery.sources.passive.talent_com_fr import TalentComFrSource
from discovery.sources.passive.tecnoempleo import TecnoempleoSource
from discovery.work_mode import names_place

SG = {"locations": ["Barcelona, Spain", "Remote"], "nearby_km": 30}
PARIS = {"locations": ["Paris, France"], "nearby_km": 30}
SAN_DIEGO = {"locations": ["San Diego, California, United States"], "nearby_km": 30}


@pytest.mark.parametrize("profile, location, remote, expected", [
    (SG, "Sabadell, Catalonia, Spain", False, True),          # 18 km
    (SG, "Terrassa, Catalonia, Spain", False, True),          # 23 km
    (SG, "Mataró", False, True),                              # 29 km
    (SG, "Sant Cugat del Vallès, Catalonia, Spain", False, True),
    (SG, "Vilanova i la Geltrú, Catalonia, Spain", False, False),   # 41 km
    (SG, "Girona, Catalonia, Spain", False, False),
    (SG, "Madrid, Community of Madrid, Spain", False, False),  # Madrid is also a region: the city inside it
    (SG, "Madrid", False, False),
    (SG, "Zürich, Switzerland", False, False),
    (SG, "Seattle, WA", True, True),                          # remote: never checked for distance
    (SG, "Catalonia, Spain", False, True),                    # a region holding Barcelona: kept
    (SG, "Spain", False, True),                               # a country only: kept
    (SG, "Greater Barcelona Metropolitan Area", False, True),  # an area name: read as Barcelona
    (PARIS, "Saint-Denis, Île-de-France, France", False, True),   # the one 9 km away
    (PARIS, "Saint-Denis-sur-Sarthon", False, False),             # 181 km
    (PARIS, "France", False, True),
    (PARIS, "Anywhere", True, False),                         # remote, the profile has no "Remote"
    (SAN_DIEGO, "Chula Vista, CA", False, True),              # CA = California here
    (SAN_DIEGO, "Seattle, WA", False, False),
])
def test_nearby_km(source, profile, location, remote, expected):
    assert source._matches_profile({"remote": remote, "location": location}, profile) is expected


@pytest.mark.parametrize("location, expected", [
    ("Madrid, Spain; Barcelona, Spain", True),                         # one of the places is near
    ("Paris, France; Lyon, France; Barcelona, Spain (hybrid)", True),
    ("Madrid, Spain; Berlin, Germany", False),                         # every place found, all far
    ("Madrid, Spain; Atlantis", None),                                 # a place not found, none near
])
def test_a_location_listing_several_places_is_near_when_one_of_them_is(location, expected):
    """P513: a job offered in several places ("Madrid, Spain; Barcelona, Spain") is near when one of them is."""
    assert places.within_reach(location, SG) is expected


@pytest.mark.parametrize("location, expected", [
    ("Rotterdam, Netherlands", True),          # GeoNames' English name is "The Netherlands"
    ("Netherlands", True),
    ("Países Bajos", True),                    # Spanish, a language Scout reads
    ("Nederland", True),                       # the country's own language, as before
    ("Spain", False),
    ("Granada", False),                        # Spanish for Grenada, but the town in Spain has people
])
def test_a_country_is_found_under_its_names_in_the_languages_scout_reads(location, expected):
    """P514: a country is also known under its names in English and the languages Scout reads, not only under
    GeoNames' English name and its own languages' names; never a name a place with people has."""
    assert places.outside_country(location, SG) is expected


@pytest.mark.parametrize("location, expected", [
    ("Remote", None),                          # not Remote, Oregon
    ("Hybrid (Remote)", None),
    ("Flexible / Remote", None),
    ("Berlin; Munich; Remote", None),          # Berlin and Munich far, "Remote" no place
    ("Barcelona; Remote", True),
])
def test_a_work_mode_word_alone_is_not_a_place(location, expected):
    """P515: "Remote", "Hybrid", "Flexible" alone name no place: not found, never Remote in Oregon."""
    assert places.within_reach(location, SG) is expected


@pytest.mark.parametrize("profile, title, location, expected", [
    (SG, "Senior Sales Engineer - North America", "Remote", False),   # a remote job for another region
    (SG, "Strategic Account Executive - Turkey", "Remote", False),
    (SG, "Product Manager", "Remote", True),                           # restriction unknown: kept
    (SG, "Product Manager", "Flexible / Remote", True),
    (SG, "Product Manager", "Hybrid", True),                           # not remote: no place, kept as before
    (PARIS, "Product Manager", "Remote", False),                       # the profile takes no remote job
])
def test_a_job_whose_location_is_only_remote_is_a_remote_job(source, profile, title, location, expected):
    """P515: a job the site does not mark remote whose location says only "Remote" is kept or dropped as a remote
    job: its title's countries count."""
    assert source._matches_profile({"remote": False, "title": title, "location": location}, profile) is expected


@pytest.mark.parametrize("location, expected", [
    ("United Arab Emirates", False),                  # another country only
    ("Brussels Region, Belgium (hybrid)", False),
    ("Riyadh Region", False),                         # an area around a far place
    ("Antwerp Metropolitan Area", False),
    ("Charleroi Metropolitan Area (hybrid)", False),
    ("Greater Madrid Area", False),
    ("Spain", True),                                  # the profile's country, a region of it
    ("Catalonia, Spain", True),
    ("Greater Barcelona Metropolitan Area", True),    # an area around a place within nearby_km
    ("Barcelona Metropolitan Area (hybrid)", True),
])
def test_onsite_job_under_another_country_or_far_area_is_dropped(source, location, expected):
    assert source._matches_profile({"remote": False, "location": location}, SG) is expected


@pytest.mark.parametrize("location, expected", [
    ("MD, Spain", False),                         # Indeed's code of the Madrid region: every place of it far
    ("VC, Spain", False),                         # the Valencian Community
    ("Centro-Madrid, MD, Spain", False),          # a place not found: read as its region
    ("CT, Spain", True),                          # Catalonia holds Barcelona
    ("Sant Martí-Barcelona, CT, Spain", True),
    ("Spain", True),                              # a country only: kept
])
def test_an_on_site_job_placed_only_in_a_far_region_is_dropped(source, location, expected):
    """P639: a region's ISO 3166-2 code within the country named with it is read as its region, and a place not
    found as the region named after it; a region whose every place is beyond nearby_km is far."""
    assert source._matches_profile({"remote": False, "location": location}, SG) is expected


@pytest.mark.parametrize("location, expected", [
    ("Berlin Office, DE", False),          # lever: "Office" hides "Berlin" from the place lookup
    ("Paris HQ, FR", False),               # "HQ" is already a filler word, but was never stripped here
    ("Barcelona Office, ES", True),        # a filler word does not hide a place within reach
])
def test_a_filler_word_glued_to_a_place_does_not_hide_it(source, location, expected):
    """P159: Lever writes a job's office as "<City> Office" (or "<City> HQ"); "Office"/"HQ" are stripped
    like any other filler word before the place is looked up, so the job's own city and country are found."""
    assert source._matches_profile({"remote": False, "location": location}, SG) is expected


@pytest.mark.parametrize("location, expected", [
    ("All France (remote) (hybrid)", False),          # ashby, 26 Oct
    ("Anywhere in Québec", False),
    ("Anywhere in Spain (hybrid)", True),
    ("All Spain", True),
])
def test_a_whole_country_or_region_written_all_or_anywhere_in_is_read(source, location, expected):
    """S42: "All France" is France, "Anywhere in Québec" is Québec (5,674 km from Barcelona)."""
    assert source._matches_profile({"remote": False, "location": location}, SG) is expected


@pytest.mark.parametrize("location, expected", [
    ("Bruxelles - Saint-Gilles, Bruxelles", False),
    ("Madrid - Getafe, Madrid", False),
    ("Barcelona - Badalona, Barcelona", True),
    ("Madrid - Barcelona", True),                     # two cities: the nearest one
])
def test_a_place_written_city_dash_district_is_found(source, location, expected):
    assert source._matches_profile({"remote": False, "location": location}, SG) is expected


def test_nearby_km_closest_of_same_name():
    assert distance_km("Saint-Denis", profile_cities(PARIS)) < 15


def test_nearby_km_setting():
    job = {"remote": False, "location": "Vilanova i la Geltrú"}
    assert TecnoempleoSource(with_settings({"cache_dir": "unused"}))._matches_profile(job, {**SG, "nearby_km": 50}) is True
    assert TecnoempleoSource(with_settings({"cache_dir": "unused"}))._matches_profile(job, {"locations": ["Barcelona, Spain"]}) is False  # 30 by default


@pytest.mark.parametrize("location, expected", [
    ("Barcelona, CT, ES (hybrid)", True),
    ("Cornellà de Llobregat, CT, ES (hybrid)", True),   # accents ignored
    ("Sant Cugat del Vallès, CT, ES (hybrid)", True),
    ("Gavà, CT, ES (hybrid)", True),
    ("Madrid, MD, ES (hybrid)", False),
    ("Pozuelo de Alarcón, MD, ES (hybrid)", False),
    ("Zürich, Switzerland (hybrid)", False),
])
def test_nearby_km_hybrid(source, location, expected):
    assert source._matches_profile({"remote": False, "tags": ["hybrid"], "location": location}, SG) is expected


@pytest.mark.parametrize("plugin", [IndeedEsSource, IndeedFrSource, JobupChSource, TalentComFrSource,
                                    TecnoempleoSource])
@pytest.mark.parametrize("location, expected", [
    ("الرياض, S01, Saudi Arabia (hybrid)", False),     # place not found, another country
    ("Cornellà de Llobregat, CT, ES (hybrid)", True),
    ("Ciudad Inventada (hybrid)", True),                 # place not found, no country named
])
def test_a_hybrid_job_in_another_country_is_dropped(tmp_path, plugin, location, expected):
    source = plugin(with_settings({"cache_dir": str(tmp_path)}))
    job = {"remote": False, "tags": ["hybrid"], "location": location}
    assert source._matches_profile(job, SG) is expected


@pytest.mark.parametrize("title, location, expected", [
    ("Product Manager", "Remote – US only", False),
    ("Product Manager", "Remote (Canada)", False),
    ("Product Manager", "Remote: CA, US", False),
    ("Product Manager", "Remote: United States (San Francisco)", False),
    ("Product Manager", "United States", False),
    ("Product Manager (Remote, US)", "", False),             # the title names the country
    ("Product Manager", "Remote – EU", True),
    ("Product Manager", "Remote: Europe", True),
    ("Product Manager", "Remote-EMEA", True),
    ("Product Manager", "Remote: Latin America, Europe, CA, US", True),
    ("Product Manager", "Anywhere in the World", True),
    ("Product Manager", "Spain", True),
    ("Product Manager", "Remote", True),                     # no country: kept
    ("Product Manager", "", True),
    ("Product Manager", "London", True),                     # a city only: kept
    ("Product Manager", "Charlotte, NC", True),              # a city and its state: kept
    ("Product Manager", "San Francisco, CA", True),
    ("AI/ML Engineer (GenAI)", "100% remoto", True),         # codes in a title are the job's words
    ("Technical Recruiter (gn)", "Berlin", True),
    ("Enterprise Account Manager - Benelux", "Barcelona", True),   # the job is in the profile's city
    ("Head of Demand Generation (Remote, United Kingdom)", "Remote", False),
    ("Product Manager", "Remote, UAE", False),                # P520: a common abbreviation, not GeoNames' name
    ("Product Manager", "Remote, KSA; Remote, UAE", False),
])
def test_remote_country_reach(source, title, location, expected):
    assert source._matches_profile({"remote": True, "title": title, "location": location}, SG) is expected


@pytest.mark.parametrize("title, location, expected", [
    ("Product Manager", "Remote, Trinidad and Tobago", False),
    ("Product Manager", "Remote, Bosnia and Herzegovina", False),
    ("Product Manager", "Remote - Saint Vincent and the Grenadines", False),
    ("Product Manager", "Remote: Bosnia and Herzegovina, Europe", True),       # Europe is named too
    ("Product Manager", "Remote, Spain and Portugal", True),                  # still read as two countries
    ("Sales and Marketing Manager", "Remote", True),                         # "and" in the title names no country
])
def test_a_country_whose_own_name_holds_and_is_read_whole(source, title, location, expected):
    """P517: "Bosnia and Herzegovina" is cut at "and" into "Bosnia" and "Herzegovina", neither a country: the
    restriction was read as unknown and the job kept for every profile. The whole piece is now checked against
    the country list before being cut at "and"."""
    assert source._matches_profile({"remote": True, "title": title, "location": location}, SG) is expected


@pytest.mark.parametrize("title, location, expected", [
    ("Sales Engineer (EMEA)", "Ireland; United Kingdom", False),   # the location's countries decide
    ("Sales Engineer (EMEA)", "Remote", True),                     # no country in the location: the title decides
])
def test_a_location_naming_countries_decides_over_a_title_region(source, title, location, expected):
    assert source._matches_profile({"remote": True, "title": title, "location": location}, SG) is expected


def test_remote_country_reach_printed():
    assert residence(SG) == ("lives in Barcelona, Spain; remote jobs kept when open to "
                             "Spain, EU, Europe, EMEA, Schengen, EEA, Iberia or worldwide")
    assert residence({"locations": ["Remote"]}) == "no city; remote jobs kept from every country"


@pytest.mark.parametrize("city", [
    "Barcelona, Spain", "Paris, France", "Munich, Germany", "München, Germany", "Zürich, Switzerland",
    "San Diego, California, United States", "San Diego, CA, US", "San Diego, California, USA",
    "London, United Kingdom",                 # London and the City of London, 2 km apart: one place
    "Milan, Lombardy, Italy",
])
def test_nearby_km_profile_city(city):
    assert len(profile_cities({"locations": [city]})) == 1


@pytest.mark.parametrize("city", [
    "Barcelona",                              # Spain, Venezuela…
    "San Diego, United States",               # California and Texas
    "Milan, Italy",                           # Milan and 3 hamlets named Milan
    "Nowhereville, Spain",
    "Barcelona, Atlantis",
])
def test_nearby_km_profile_city_must_be_one_place(city):
    with pytest.raises(ValueError, match="State or region"):
        profile_cities({"locations": [city]})


def test_a_city_unknown_or_naming_several_places_is_left_out():
    profile = {"locations": ["Nowhereville, Spain", "Barcelona, Spain", "Barcelona", "Remote"], "nearby_km": 30}
    kept, not_found = without_unknown_cities(profile)
    assert kept == {"locations": ["Barcelona, Spain", "Remote"], "nearby_km": 30}
    assert not_found == ["Nowhereville, Spain", "Barcelona"]
    assert len(profile_cities(kept)) == 1
    assert without_unknown_cities(SG) == (SG, [])


def test_city_name():
    assert city_name("Barcelona, Spain") == "Barcelona"
    assert city_name("Madrid") == "Madrid"


def test_nearby_km_place_data_refresh(tmp_path, monkeypatch):
    """Fresh data is not downloaded again; a failed refresh keeps the older data; no data at all stops."""
    import requests
    calls = []
    monkeypatch.setattr(requests, "get", lambda *a, **k: calls.append(a) or (_ for _ in ()).throw(OSError("offline")))
    db = tmp_path / "places.sqlite"
    sample = places.PLACES_DB
    monkeypatch.setattr(places, "PLACES_DB", db)
    with pytest.raises(RuntimeError, match="no place data"):
        places.update_places(refresh_days=30, timeout=5)
    shutil.copy(sample, db)
    places.update_places(refresh_days=30, timeout=5)
    assert calls == [("https://download.geonames.org/export/dump/allCountries.zip",)]   # fresh: only the first try
    old = time.time() - 31 * 86400
    os.utime(db, (old, old))
    places.update_places(refresh_days=30, timeout=5)                 # older than 30 days: tried, kept
    assert len(calls) == 2 and db.exists()


def test_a_country_or_region_in_its_own_language_is_not_read_as_a_far_town(source, tmp_path, monkeypatch):
    """S29: "España" or "Cataluña" is Spain or Catalonia, never a town of that name in Mexico or Colombia
    nor an empty hamlet named España in Spain; a city inside it is still found. Only the country's own
    languages count: "Granada" (Spanish for Grenada) names no country. A name shared with a region of
    fewer people is the town: "Charlotte" is Charlotte, North Carolina, not the parish of Saint Vincent
    (French "Charlotte"). Data built before is rebuilt."""
    for location in ("España", "Espanya", "Cataluña", "Catalunya", "Barcelona, Cataluña, España"):
        assert source._matches_profile({"remote": False, "location": location}, SG) is True, location
    assert source._matches_profile({"remote": False, "location": "Madrid, España"}, SG) is False
    for location in ("Charlotte", "Charlotte, NC"):
        assert source._matches_profile({"remote": False, "location": location}, SG) is False, location
    assert distance_km("Madrid, Philippines", profile_cities(SG)) > 10000      # the country written wins
    assert places._countries_named("España") == {"ES"}
    assert places._countries_named("Hispania") == set()                   # historic
    assert places._countries_named("Spanien") == {"ES"}                    # P514: German, a language Scout reads
    assert places._countries_named("Granada") == set()
    assert source._matches_profile({"remote": True, "title": "Product Ops", "location": "Remote, Deutschland"}, SG) is False
    import requests
    calls = []
    monkeypatch.setattr(requests, "get", lambda *a, **k: calls.append(a) or (_ for _ in ()).throw(OSError("offline")))
    db = tmp_path / "places.sqlite"
    shutil.copy(places.PLACES_DB, db)
    monkeypatch.setattr(places, "PLACES_DB", db)
    places.update_places(refresh_days=30, timeout=5)
    assert calls == []                                                 # built by this code: not downloaded
    with places.sqlite3.connect(db) as con:
        con.execute("PRAGMA user_version = 1")
    con.close()
    places.update_places(refresh_days=30, timeout=5)                 # fresh, but built by an older version
    assert len(calls) == 1 and db.exists()


EN_COUNTRIES = {"remote_countries": {"en": ["Belgium", "Luxembourg", "Saudi Arabia", "United Arab Emirates", "Qatar"]}}


@pytest.mark.parametrize("languages, location, expected", [
    (["en", "es"], "Riyadh, Saudi Arabia", True),             # a country of remote_countries.en
    (["en", "es"], "Belgium", True),
    (["en", "es"], "Remote – US only", False),                # other countries: still dropped
    (["es"], "Riyadh, Saudi Arabia", False),                  # the profile does not read English
])
def test_remote_countries_of_the_profile_languages(languages, location, expected):
    """P339: a remote job naming a country of `remote_countries` for one of the profile's languages is kept."""
    job = {"remote": True, "title": "Product Ops", "location": location}
    assert TecnoempleoSource(with_settings({"cache_dir": "unused", **EN_COUNTRIES}))._matches_profile(job, {**SG, "languages": languages}) is expected


def test_reach_countries_are_the_cities_countries_then_the_remote_countries():
    """P024: where a search for the profile's jobs looks, each country once."""
    profile = {"locations": ["Barcelona, Spain", "Paris, France", "Remote"], "languages": ["en"]}
    assert places.city_countries(profile) == [("Barcelona", "ES"), ("Paris", "FR")]
    assert places.reach_countries(profile, EN_COUNTRIES) == ["ES", "FR", "BE", "LU", "SA", "AE", "QA"]


@pytest.mark.parametrize("location, expected", [
    ("Bizkaia", False),                  # a province, Bilbao 470 km away
    ("Vizcaya (hybrid)", False),         # the province in Spanish
    ("Bizkaia, Spain", False),
    ("Asturias", False),                 # a region, Oviedo 690 km away
    ("Catalonia", True),                 # a region holding Barcelona
    ("Bizkaia, Barcelona", True),        # other parts not countries (a list of places): not found, kept
    ("Spain", True),                     # a country only: not found, kept
])
def test_a_job_placed_by_its_region_or_province_is_near_when_one_of_its_towns_is(source, location, expected):
    """S39 (§3): a job whose place is a region or a province is near when one of its places with people or a
    seat is within nearby_km of the profile's cities, else dropped."""
    assert source._matches_profile({"remote": False, "location": location, "tags": ["hybrid"]}, SG) is expected
    assert source._matches_profile({"remote": False, "location": location}, SG) is expected


def test_a_region_or_province_in_a_list_of_places_is_read(source):
    """P491 (§3): a location listing several places ("Madrid - Bizkaia") is near when one of them is, a region or a
    province among them read as its places with people or a seat."""
    bilbao = {"locations": ["Bilbao, Spain"], "nearby_km": 30}
    assert source._matches_profile({"remote": False, "location": "Madrid (hybrid) - Bizkaia"}, bilbao) is True
    assert source._matches_profile({"remote": False, "location": "Madrid (hybrid) - Asturias"}, bilbao) is False


@pytest.mark.parametrize("profile, expected", [
    (SG, False),                                                       # Tenerife, 2,200 km away
    ({"locations": ["Santa Cruz de Tenerife, Canary Islands, Spain"], "nearby_km": 30}, True),
])
def test_a_place_written_with_sta_for_santa_is_found(source, profile, expected):
    """S40 (§3): tecnoempleo writes the province "Sta. Cruz de Tenerife": read as Santa Cruz de Tenerife."""
    assert source._matches_profile({"remote": False, "location": "Sta. Cruz de Tenerife"}, profile) is expected


def test_a_region_or_province_is_not_found_with_place_data_built_before(source, tmp_path, monkeypatch):
    """S39: data built by an older version, kept when its refresh failed, has no provinces: a region or a province
    is not found, as before, and nothing fails."""
    db = tmp_path / "places.sqlite"
    shutil.copy(places.PLACES_DB, db)
    with places.sqlite3.connect(db) as con:
        con.executescript("DROP TABLE province; DROP TABLE seat;")
    con.close()
    monkeypatch.setattr(places, "PLACES_DB", db)
    for cached in (places._db, places._candidates, places._resolve, places._area, places._towns):
        cached.cache_clear()
    try:
        assert places.within_reach("Bizkaia", SG) is None
        assert source._matches_profile({"remote": False, "location": "Asturias"}, SG) is True
    finally:
        places._db().close()
        for cached in (places._db, places._candidates, places._resolve, places._area, places._towns):
            cached.cache_clear()


@pytest.mark.parametrize("location, residence, expected", [
    ("London", True, False),                  # a town only in other countries: GB, KI, US, CA
    ("Remote · Charlotte, NC", True, False),  # narrowed by its state
    ("Remote · Madrid", True, True),          # one of the towns of that name is in the profile's country
    ("Riyadh", True, True),                   # in a remote_countries country of the profile's language (en)
    ("Remote", True, True),                   # no town named
    ("Remote · Worldwide", True, True),
    ("London", False, True),                  # a source whose place is not where the person must live: kept
])
def test_a_remote_job_whose_place_is_only_in_other_countries_is_dropped(tmp_path, location, residence, expected):
    """S41 (§3): on a source whose remote job's place is where the person must live (REMOTE_PLACE_IS_RESIDENCE),
    a place with people or a seat only in other countries than the profile's and its remote_countries drops the job;
    on any other source a town says nothing."""
    class Source(TecnoempleoSource):
        REMOTE_PLACE_IS_RESIDENCE = residence
    source = Source(with_settings({"cache_dir": str(tmp_path)}))
    job = {"remote": True, "title": "Product Manager", "location": location}
    assert source._matches_profile(job, {**SG, "languages": ["en"]}) is expected


@pytest.mark.parametrize("location, residence, expected", [
    ("Llay, Wrexham", True, False),    # its only Llay: a place in GB with no people or seat
    ("Valencia", True, True),
    ("Llay, Wrexham", False, True),    # a source whose place is not where the person must live: kept
])
def test_a_residence_place_with_only_small_places_in_other_countries_drops_the_job(tmp_path, location, residence,
                                                                                   expected):
    """P512 (§3): on a source whose remote job's place is where the person must live, a place that names no place
    with people or a seat is read from its places without them: all in other countries drops the job."""
    class Source(TecnoempleoSource):
        REMOTE_PLACE_IS_RESIDENCE = residence
    source = Source(with_settings({"cache_dir": str(tmp_path)}))
    job = {"remote": True, "title": "Accounts Clerk", "location": location}
    assert source._matches_profile(job, SG) is expected


@pytest.mark.parametrize("location, residence, expected", [
    ("Remote · London", True, False),     # a town only in other countries, whatever region the title names
    ("Remote · Valencia", True, True),
    ("Remote · London", False, True),     # a source whose place is not where the person must live: the title decides
])
def test_the_place_where_the_person_must_live_decides_before_the_title(tmp_path, location, residence, expected):
    """S69 (§3): on a source whose remote job's place is where the person must live, that place decides before the
    title: "Sales Manager, Revenue Generation - EMEA" in "Remote · London" is dropped (remote.es)."""
    class Source(TecnoempleoSource):
        REMOTE_PLACE_IS_RESIDENCE = residence
    source = Source(with_settings({"cache_dir": str(tmp_path)}))
    job = {"remote": True, "title": "Sales Manager, Revenue Generation - EMEA", "location": location}
    assert source._matches_profile(job, SG) is expected


@pytest.mark.parametrize("place, country, expected", [
    ("Kyiv", "Ukraine", "Kyiv, Ukraine"),
    ("Remote", "France", "Remote, France"),
    ("New York, NY (HQ)", "USA", "New York, NY (HQ), USA"),
    ("Remote (US)", "United States", "Remote (US)"),                                     # names its country
    ("Paris, France; Barcelona, Spain", "European Union", "Paris, France; Barcelona, Spain"),
    ("Remote · Worldwide", "USA", "Remote · Worldwide"),                                 # names the whole world
    ("Tbilisi", None, "Tbilisi"),
])
def test_a_place_is_written_with_the_country_the_site_gives_it(place, country, expected):
    """P510 (R9): a place is written with its site's country unless it already names a country, a region or the
    whole world."""
    assert places.with_country(place, country) == expected


def test_a_flag_emoji_glued_to_a_place_does_not_block_its_country():
    """P523: a flag emoji glued to a place name ("Lyon 🇫🇷") is stripped before the place is resolved, so the
    country code written next to it (Agicap's own `country` on lever) is still read, instead of the whole
    job being kept for every profile."""
    location = "Lyon \U0001F1EB\U0001F1F7, FR"
    assert places._place_countries(location) == {"FR"}
    job = {"remote": True, "title": "Account Manager", "location": location}
    assert places.remote_open_to(job, SG, place_is_residence=True) is False


@pytest.mark.parametrize("profile, location, expected", [
    (SG, "Remote, must live in Germany", False),
    (SG, "Remote – US residents only", False),
    (SG, "Remote", None),
    (SG, "Remote, must live in Spain", True),
    (SG, "Remote, must reside in Germany", False),
    (SG, "Remote, living in Germany", False),
    (SG, "Remote, residents of Germany", False),
    (PARIS, "Remote, must live in Spain", False),
    (PARIS, "Remote, must live in France", True),
    (SG, "Remoto, solo Francia", False),
    (SG, "Remoto, residir en España", True),
    (SG, "Remoto, todo el mundo", True),
    (SG, "Teletrabajo - Europa", True),
    (SG, "Remoto - Alemania", False),
    (SG, "Télétravail, résider en Allemagne", False),
    (SG, "Royaume-Uni uniquement", False),
    (SG, "Remote, nur Deutschland", False),
    (SG, "Op afstand, woonachtig in Spanje", None),          # "Spanje" is not in the test data: names no country
    (PARIS, "Télétravail, résider en France", True),
    (PARIS, "Télétravail, monde entier", True),
    (PARIS, "Remoto, Unión Europea", True),
    (SG, "Remote - Granada", None),                          # the town in Spain: names no country
])
def test_a_residence_limit_in_the_job_s_words_limits_it_to_that_country(profile, location, expected):
    """S43 (R9): the words around a country ("must live in", "residir en", "uniquement", "nur", "worldwide",
    "Europa") are read in every language Scout reads, and the job is open only to a profile living there."""
    job = {"remote": True, "title": "Product Manager", "location": location}
    assert places.remote_open_to(job, profile) is expected


@pytest.mark.parametrize("description, expected", [
    ("You must live in the United States to apply.", False),
    ("Candidates must be based in the UK and have 5 years of Jira experience.", False),
    ("This role is open to US residents only.", False),
    ("Remote (US-based only). Great benefits.", False),
    ("Debe residir en Alemania para aplicar.", False),
    ("Le candidat doit résider en Allemagne.", False),
    ("You must be based in Europe or the US.", True),             # Europe holds Spain
    ("Must live in Spain.", True),
    ("Applicants must be based in Europe or anywhere in the world.", True),    # the whole world
    ("Our office in New York serves clients in Canada.", None),   # countries named, no limit
    ("You must live in a European time zone.", True),             # "a European": Europe
    ("You must live in a time zone close to ours.", None),        # no country named
    ("Join our fully remote team.", None),
    ("Location: remote (India only). Experience: 2 years.", False),
    ("Open to candidates outside the United States only.", None),  # the countries left out
    ("Manchester, UK, only 1 or 2 days to office.", None),          # "only" inside the sentence
    ("Please note we can only accept candidates over 18.", None),  # "can" is no country code
])
def test_a_residence_limit_in_the_description_limits_a_remote_job(description, expected):
    """S50 (R9): a remote job whose location and title name no country was kept whatever its description said
    ("You must live in the United States"); a limit to where the person lives, in the description, now decides."""
    job = {"remote": True, "title": "Jira Administrator", "location": "Remote", "description": description}
    assert places.remote_open_to(job, SG) is expected


def test_a_limit_in_the_location_wins_over_the_description():
    """S50: the description is read only when the location and title name no country."""
    job = {"remote": True, "title": "Jira Administrator", "location": "Remote – EU", "description": "Must live in the US."}
    assert places.remote_open_to(job, SG) is True


@pytest.mark.parametrize("description, permits, expected", [
    ("You must be authorized to work in the United States.", ["United States"], True),
    ("You must be authorized to work in the United States.", [], False),
    ("Valid UK work permit required.", ["United States"], False),
    ("Must be eligible to work in the EU.", [], True),               # the EU holds Spain
    ("Se requiere permiso de trabajo en Francia.", [], False),
    ("Autorisation de travail en Allemagne exigée.", [], False),
    ("You must be authorized to work in the US and live in the US. Must live in the US.", ["United States"], False),
])
def test_a_work_permit_limit_in_the_description_is_open_to_the_profiles_work_permits(description, permits, expected):
    """S51 (R9): a remote job asking for a permit to work in another country is kept only when the profile's
    `work_permits` name that country; a limit to where the person lives still drops it."""
    job = {"remote": True, "title": "Jira Administrator", "location": "Remote", "description": description}
    assert places.remote_open_to(job, {**SG, "work_permits": permits}) is expected


@pytest.mark.parametrize("description, kept", [
    ("Imprescindible residir en la Comunidad de Madrid.", False),
    ("Se requiere residencia en Madrid.", False),
    ("Vivir en Madrid es un requisito imprescindible.", False),
    ("Residencia en Madrid, España.", False),                         # the country says where Madrid is
    ("Vous devez résider en Centre Val de Loire.", False),            # GeoNames: "Centre-Val de Loire"
    ("You must live in Madrid.", False),
    ("Vous devez résider à Madrid.", False),
    ("- Estar empadronado y residir en Madrid.", False),
    ("Requisitos: \n· Residir en Madrid para la organización de eventos.", False),
    ("En caso de residir en Madrid, 1 día presencial.", True),
    ("Must be located in the Western Region.", True),                 # no place's name
    ("Residencia en Barcelona o Madrid", True),                       # one of the places fits
    ("Imprescindible residir en Cataluña.", True),                    # a region holding Barcelona
    ("Imprescindible residir en Madrid o en España.", True),
    ("Residencia en Madrid o alrededores. (no imprescindible)", True),   # a wish
    ("Valorable residencia en Madrid.", True),
    ("Se valorará:\n- Inglés\n- Residencia en Madrid", True),
    ("Residencia en Madrid deseable.", True),
    ("No es necesario residir en Madrid.", True),
    ("Imprescindible residir en Atlantis.", True),                    # a place not found
    ("Imprescindible residir en Madrid o Atlantis.", True),
    ("You must be based in Central or Pacific time zones.", True),
    ("Administrativo para residencia en Madrid.", True),              # a care home
    ("Residencia en Madrid para personas mayores busca administrativo.", True),
    ("Híbrida 2 días en oficina para residentes en Madrid.", True),   # an option
    ("Join a team of 20 people based in Madrid.", True),
])
@pytest.mark.parametrize("location", ["Remote", "Spain", "Madrid, Spain"])
def test_a_remote_job_that_requires_living_far_from_the_profiles_cities_is_dropped(source, location, description, kept):
    """S76 (§3): a remote job whose ad says "Imprescindible residir en la Comunidad de Madrid" was kept for a person in
    Barcelona; the place where the person must live now decides, whatever the job's location says."""
    job = {"remote": True, "title": "Administrativo", "location": location, "description": description}
    assert source._matches_profile(job, SG) is kept


def test_a_job_near_the_profiles_cities_is_kept_whatever_place_its_ad_requires(source):
    """S76 (§3): a job within reach of Barcelona is kept as an on-site one is."""
    job = {"remote": True, "title": "Administrativo", "location": "Barcelona, Spain",
           "description": "Imprescindible residir en Madrid."}
    assert source._matches_profile(job, SG) is True


def test_every_language_scout_reads_has_its_words():
    """S43: each language Scout reads has its remote, filler, world and region words."""
    assert set(places._WORDS) == set(places._LANGS)
    for lang, words in places._WORDS.items():
        assert words["remote"] and words["filler"] and words["world"] and words["regions"], lang


def test_no_word_around_a_country_is_a_country_name_or_code():
    """S43: a word taken out around a country ("de", "au", "so") is never itself a country's name or code; "in"
    (India's code) is the English word far more often."""
    words = {w for lang in places._WORDS.values() for key in ("remote", "filler") for w in lang[key]} - {"in"}
    clash = {w for w in words if places._db().execute("SELECT 1 FROM country WHERE name = ?", (w,)).fetchone()}
    assert clash == set()


def test_a_foreign_country_name_shared_with_a_small_town_is_the_country():
    """S43: "Alemania" (a town of 9 people in Mexico) is Germany; "Granada" (233,532 people in Spain) stays the town."""
    assert places._countries_named("Alemania") == {"DE"}
    assert places._countries_named("Allemagne") == {"DE"}
    assert places._countries_named("Granada") == set()


@pytest.mark.parametrize("location", ["Remoto", "Télétravail", "Op afstand", "Weltweit"])
def test_a_location_saying_only_remote_in_any_language_is_remote(location):
    """S43: "Remoto", "Télétravail", "Op afstand" or "Weltweit" alone says only that the job is remote."""
    assert places.remote_only(location) is True


SITE_PROVINCES = {"9": ["Barcelona"], "51": ["Vizcaya", "Bizkaia"], "33": ["Madrid"]}


@pytest.mark.parametrize("locations, km, expected", [
    (["Barcelona, Spain", "Remote"], 30, ["9"]),               # Badalona, 9 km away, is in the Barcelona province
    (["Barcelona, Spain", "Bilbao, Spain"], 30, ["51", "9"]),   # every city, nearest province first
    (["Barcelona, Spain"], 5, []),                              # no town of a province within 5 km
    (["Paris, France", "Remote"], 30, []),                      # no city in the site's country
    (["Remote"], 30, []),
])
def test_the_provinces_within_reach_of_the_profile_cities(locations, km, expected):
    assert provinces_within_reach({"locations": locations, "nearby_km": km}, SITE_PROVINCES, "ES") == expected


@pytest.mark.parametrize("location", ["Großbeeren", "Grossbeeren", "GROẞBEEREN"])
def test_a_town_written_with_eszett_is_found_like_the_one_written_with_ss(source, location):
    """S22: an on-site job in "Großbeeren" (20 km from Berlin) is dropped for Barcelona and kept for Berlin."""
    job = {"remote": False, "location": location}
    assert places.within_reach(location, SG) is False
    assert source._matches_profile(job, SG) is False
    assert source._matches_profile(job, {"locations": ["Berlin, Germany"], "nearby_km": 30}) is True


@pytest.mark.parametrize("location", ["Großbritannien und Nordirland", "Grossbritannien und Nordirland"])
def test_a_country_written_with_eszett_is_found_like_the_one_written_with_ss(location):
    """S22: the place data's own names are read the same way as a job's."""
    assert places.with_country(location, "Germany") == location


def test_place_data_that_keeps_eszett_is_built_again(tmp_path, monkeypatch):
    """S22: data of version 5 holds names with "ß": it is downloaded again."""
    import requests
    calls = []
    monkeypatch.setattr(requests, "get", lambda *a, **k: calls.append(a) or (_ for _ in ()).throw(OSError("offline")))
    db = tmp_path / "places.sqlite"
    shutil.copy(places.PLACES_DB, db)
    monkeypatch.setattr(places, "PLACES_DB", db)
    con = places.sqlite3.connect(db)
    con.execute("PRAGMA user_version = 5")
    con.commit()
    con.close()
    places.update_places(refresh_days=30, timeout=5)
    assert len(calls) == 1 and db.exists()


def test_a_city_of_the_profile_written_with_eszett_is_named_with_ss():
    """S22: a remote job "Grossbeeren or Remote" names the profile's city "Großbeeren"."""
    assert names_place("Grossbeeren or Remote", ["Großbeeren"]) is True
