import pytest

from discovery.work_mode import keep_hybrid, work_mode


@pytest.mark.parametrize("title, text, site_says_remote, expected", [
    # full remote from the ad's words
    ("Product Owner", "This is a fully remote position.", False, "remote"),
    ("Remote Product Owner", "", False, "remote"),
    ("Administrativo/a contable 100% teletrabajo", "", False, "remote"),
    ("x", "modalidad 100% teletrabajo.", False, "remote"),
    ("x", "Poste en télétravail complet.", False, "remote"),
    # partial home office: hybrid, even when the site flags the job remote
    ("x", "Télétravail 2 jours / semaine", True, "hybrid"),
    ("x", "Modelo híbrido: 2 días de teletrabajo a la semana", True, "hybrid"),
    ("x", "home office up to 2 days per week", False, "hybrid"),
    # negated phrases say the opposite
    ("x", "No hay jornada intensiva ni teletrabajo.", False, None),
    ("x", "No contemplamos  híbrido ni remoto.", False, None),
    # "remote" in another sense
    ("x", "Remote sensing engineer, on site in Bern.", False, None),
    # "hybrid" as a profile or a technology, not a work mode
    ("x", "un profil hybride de Business Analyst & Scrum Master", False, None),
    ("x", "Hybrid cloud engineer on AWS", False, None),
    ("x", "Organisation du travail hybride", False, "hybrid"),
    ("x", "Télétravail : 2j/semaine", False, "hybrid"),
    ("x", "Hybrides Arbeitsmodell (Telearbeit/Präsenz)", False, "hybrid"),
    ("x", "Ofrecemos trabajo en remoto.", False, "hybrid"),
    # an ad that names hybrid work is hybrid even when it also names a remote week or a remote option
    ("x", "Hybrid working model (2-3 days working from home per week).\n4 weeks of Flex Work per year, "
          "allowing you to work fully remotely for one full week at a time.", False, "hybrid"),
    ("x", "Modelo de trabajo híbrido adaptado a las necesidades del equipo, con posibilidad de modalidad "
          "100% remoto según la ubicación.", False, "hybrid"),
    # a full-remote phrase ends at a word end: "fully remotely" is not "fully remote"
    ("x", "You can work fully remotely for one full week.", False, None),
    ("x", "Modalidad: 100% remoto", False, "remote"),
    ("x", "Modelo de trabajo 100% remoto", False, "remote"),
    # nothing in the ad: the site's flag decides
    ("x", "", True, "remote"),
    ("x", "", False, None),
])
def test_work_mode(title, text, site_says_remote, expected):
    assert work_mode(title, text, site_says_remote) == expected


def test_fullremote_in_one_word_is_full_remote():
    """S32: "fullremote" written as one word is full remote, as "full remote" is."""
    assert work_mode("x", "You can be based anywhere in France (fullremote possible).") == "remote"


def test_remoto_in_the_title_is_remote():
    """S35: "Remoto" or "Remota" in the title is remote, as "Remote" is."""
    assert work_mode("Administrador Sistemas | Linux | GCP | Remoto", "") == "remote"
    assert work_mode("Consultor Funcional | Dynamics 365 Business Central I Remota I España", "") == "remote"
    assert work_mode("Auxiliar Administrativo en Remoto H/M", "") == "remote"
    assert work_mode("Administrador Sistemas | Linux", "") is None


def test_keep_hybrid():
    assert keep_hybrid({"tags": ["hybrid", "Permanent position"]}, {"locations": ["Barcelona, Spain"]})
    assert not keep_hybrid({"tags": ["remote"]})
    assert not keep_hybrid({"tags": None})


@pytest.mark.parametrize("location, expected", [
    ("Barcelona, CT, ES (hybrid)", True),
    ("Cornellà de Llobregat, CT, ES (hybrid)", True),   # accents ignored
    ("Sant Cugat del Vallès, CT, ES (hybrid)", True),
    ("Madrid, MD, ES (hybrid)", False),
    ("Pozuelo de Alarcón, MD, ES (hybrid)", False),
    ("Gavà, CT, ES (hybrid)", True),
])
def test_keep_hybrid_within_nearby_km(location, expected):
    profile = {"locations": ["Barcelona, Spain"], "nearby_km": 30}
    assert keep_hybrid({"tags": ["hybrid"], "location": location}, profile) is expected


def test_keep_hybrid_only_hybrid():
    assert not keep_hybrid({"tags": ["remote"], "location": "Barcelona"}, {"locations": ["Barcelona, Spain"]})
