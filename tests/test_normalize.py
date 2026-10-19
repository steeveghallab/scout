import pytest

from conftest import with_settings
from discovery.base import BaseSource
from discovery.language import language_hits


def test_lowercases():
    assert BaseSource._norm("Software Engineer") == "software engineer"


def test_strips_punctuation():
    assert BaseSource._norm("Product Manager, Growth!") == "product manager growth"


def test_collapses_whitespace():
    assert BaseSource._norm("Backend   Dev\t\tOps") == "backend dev ops"


def test_empty_and_none():
    assert BaseSource._norm("") == ""
    assert BaseSource._norm(None) == ""


def test_location_suffix_not_stripped():
    # Location is a separate field — _norm() must not strip it from the title.
    # "Software Engineer - Barcelona" stays intact so dedup hashes don't collide
    # across roles that differ only in appended location vs. specialisation suffix.
    assert BaseSource._norm("Software Engineer - Barcelona") == "software engineer barcelona"
    assert BaseSource._norm("Product Manager - AI") == "product manager ai"


def test_detect_language_french(source):
    text = "Nous recherchons un profil pour rejoindre notre équipe sur ce poste en stage"
    assert source._detect_language(text) == "fr"


def test_detect_language_spanish(source):
    text = "Buscamos un puesto para nuestro equipo, empresa en pleno crecimiento"
    assert source._detect_language(text) == "es"


def test_detect_language_english(source):
    assert source._detect_language("We are looking for an engineer to join our team and work with the product") == "en"


@pytest.mark.parametrize("text, expected", [
    # Real ads from the sources (careerjet, infojobs_api, jobfluent, remoteok)
    ("Auxiliar Administrativo/a - Documentación Banca\n,...) Apoyo a la unidad administrativa Ofrecemos: "
     "Incorporación inmediata Jornada completa", "es"),
    ("Tècnic/a de Recursos Humans\nBusquem una persona amb experiència en l’àmbit laboral, responsable, "
     "ordenada i amb ganes d’incorporar-se a un equip", "ca"),
    ("Recepcionista - AniCura Glòries Hospital Veterinari (Barcelona)\n¡Únete al equipo AniCura! AniCura "
     "Glòries Hospital Veterinari, en Barcelona, busca incorporar un/a Recepcionista", "es"),
    ("Senior Backend Engineer\nWe are looking for a self-driven and highly motivated engineer", "en"),
    ("Pessoa Desenvolvedora de Software Backend\nSomos muito mais do que uma empresa, você não", "pt"),
    ("Sales Executive Middle Market | Belém/PA ou Manaus/AM\nA Swile é a scaleup pioneira de benefícios "
     "flexíveis no Brasil e na França. A nossa missão é ajudar a oferecer um melhor ambiente de trabalho "
     "para os seus colaboradores", "pt"),
    ("Möchtest du das tägliche Leben von Millionen von Unternehmern in Deutschland verbessern? Wir sind", "de"),
])
def test_detect_language_real_ads(source, text, expected):
    assert source._detect_language(text) == expected


def test_detect_language_dutch(source):
    # Real ad (indeed_es, be.indeed.com): "de" and "en" alone tied Spanish, French and Catalan
    text = ("Project Manager\nVoor wie graag verantwoordelijkheid neemt en projecten vooruit laat gaan. Bij VMA "
            "zoeken we projectmanagers die structuur brengen, het overzicht bewaren en tegelijk dicht bij hun "
            "teams en klanten staan. Word jij ook een maker die met ons meebouwt aan de wereld van morgen?")
    assert source._detect_language(text) == "nl"


def test_detect_language_das_counts_for_german_and_portuguese(source):
    hits = language_hits("das")
    assert (hits["de"], hits["pt"]) == (1, 1)
    assert source._detect_language("Das Projekt, das Team, das Büro") == "de"


def test_detect_language_too_little_text(source):
    assert source._detect_language("") is None
    assert source._detect_language(None) is None
    assert source._detect_language("Product Manager") is None   # a title alone: no guess


@pytest.mark.parametrize("locations, location, expected", [
    (["Barcelona, Spain", "Remote"], "Anywhere", True),        # the profile takes remote jobs
    (["Barcelona, Spain", "remote"], "Anywhere", True),        # case ignored
    (["Barcelona, Spain"], "Anywhere", False),                 # no "Remote": remote jobs dropped
    (["Barcelona, Spain"], "Barcelona or Remote", True),       # still in one of the profile's cities
])
def test_remote_needs_profile_remote(source, locations, location, expected):
    assert source._matches_profile({"remote": True, "location": location}, {"locations": locations}) is expected


def test_remote_needs_profile_remote_in_a_plugin_filter():
    """A plugin filter that also keeps hybrid jobs drops a remote job too when the profile has no "Remote"."""
    from discovery.sources.passive.tecnoempleo import TecnoempleoSource
    job = {"remote": True, "location": "Madrid", "tags": ["remote"]}
    assert TecnoempleoSource(with_settings({"cache_dir": "unused"}))._matches_profile(job, {"locations": ["Barcelona, Spain"]}) is False
    assert TecnoempleoSource(with_settings({"cache_dir": "unused"}))._matches_profile(job, {"locations": ["Barcelona, Spain", "Remote"]}) is True


def test_matches_profile_location_match(source):
    normalized = {"remote": False, "location": "Barcelona, Spain"}
    assert source._matches_profile(normalized, {"locations": ["Barcelona, Spain"]}) is True


def test_matches_profile_no_match_dropped(source):
    normalized = {"remote": False, "location": "Berlin, Germany"}
    assert source._matches_profile(normalized, {"locations": ["Barcelona, Spain"]}) is False


def test_matches_profile_no_locations_configured(source):
    normalized = {"remote": False, "location": "Barcelona"}
    assert source._matches_profile(normalized, {"locations": []}) is False


@pytest.mark.parametrize("location, expected", [
    ("Rubí, CT, ES", True),            # on-site in a nearby city
    ("Sant Boi de Llobregat, CT, ES", True),
    ("Madrid, MD, ES", False),
])
def test_matches_profile_nearby_km(source, location, expected):
    profile = {"locations": ["Barcelona, Spain", "Remote"], "nearby_km": 30}
    assert source._matches_profile({"remote": False, "location": location}, profile) is expected
