import pytest

from conftest import with_settings
from discovery.place_check import SEARCH, Decision, decide, decide_mode, doubts

PROFILE = {"locations": ["Barcelona, Spain", "Remote"], "nearby_km": 30}
FRANCE_FIRST = {"locations": ["Paris, France", "Barcelona, Spain"], "nearby_km": 30}
JOB = {"title": "Associate Legal Madrid", "location": "Barcelona",
       "description": "Vamos a crecer.\nTrabajarás en  **Gavà**, cerca de la  playa.\nOficinas EN MADRID O BARCELONA."}
MADRID, BARCELONA, SABADELL = ("Madrid", "España"), ("Barcelona", "Spain"), ("Sabadell", "Spain")
UNSURE = ("Unsure", None, None)


@pytest.mark.parametrize("towns, words, expected", [
    ([MADRID], "Associate Legal Madrid", ("Too far", "Madrid", 504)),
    ([("Girona", "Spain"), MADRID], "oficinas en madrid", ("Too far", "Girona", 84)),    # every town far: the nearest
    ([MADRID, BARCELONA], "en Madrid o Barcelona", ("Fine", "Barcelona", 0)),            # one near town of two
    ([("Atlantis", "Spain"), BARCELONA], "Madrid o Barcelona", ("Fine", "Barcelona", 0)),
    ([("Gavà", "")], "trabajaras en Gava, cerca de la playa", ("Fine", "Gavà", 17)),     # accents, spaces, bold marks
    ([MADRID], "Trabajarás en Madrid", UNSURE),                                          # words absent from the ad
    ([MADRID], "amos a crecer", UNSURE),                                                 # part of a word
    ([MADRID], " ** ", UNSURE),
    ([MADRID], None, UNSURE),
    ([("Atlantis", "Spain")], "Madrid", UNSURE),                                         # unknown town
    ([("Atlantis", "Spain"), MADRID], "Madrid", UNSURE),
    ([], "Madrid", UNSURE),                                                              # no town
    ([("", "Spain")], "Madrid", UNSURE),
    ([("Vientiane", "Laos")], "Madrid", ("Too far", "Vientiane", None)),                 # another country
    ([("Madrid", "")], "Madrid", ("Too far", "Madrid", 504)),                            # no country: the profile's
    ([("Cataluña", "Spain")], "Madrid", UNSURE),                                         # a region holding a near town
    ([("Bizkaia", "Spain")], "Madrid", ("Too far", "Bizkaia", 469)),                       # a region entirely far
])
def test_the_town_of_the_ad_decides(towns, words, expected):
    """S83.2: the towns an ad gives, and its words that say them, decide whether the job is too far."""
    decision = decide(JOB, PROFILE, towns, words)
    assert isinstance(decision, Decision)
    assert decision[:2] == expected[:2]
    assert decision.km == (None if expected[2] is None else pytest.approx(expected[2], abs=10))


def test_a_near_town_of_another_country_is_fine():
    """S83.2: the distance is read before the country."""
    assert decide(JOB, FRANCE_FIRST, [SABADELL], "Madrid").result == "Fine"


@pytest.mark.parametrize("town, country, expected", [
    ("La Roca", "Spain", UNSURE),                                    # 792 km away; La Roca del Vallès: 26 km
    ("CABRERA", "", UNSURE),                                         # 591 km away; Cabrera de Mar: 25 km
    ("Valladolid", "Spain", ("Too far", "Valladolid", 578)),
    ("La Roca del Vallès", "Spain", ("Fine", "La Roca del Vallès", 26)),
    ("La Roca", "France", ("Too far", "La Roca", None)),             # the near town is in another country
])
def test_a_shortened_name_of_a_near_town_is_unsure(town, country, expected):
    """S83.9: a far town whose name starts the name of a town within `nearby_km` may be that one."""
    decision = decide({**JOB, "title": f"Vendedor/a {town}"}, PROFILE, [(town, country)], town)
    assert decision[:2] == expected[:2]
    assert decision.km == (None if expected[2] is None else pytest.approx(expected[2], abs=10))


@pytest.mark.parametrize("mode, words, expected", [
    ("Remote", "Trabajo en  REMOTO", "Remote"),
    ("Remote", "100% remoto", "Unsure"),                                  # words absent from the ad
    ("On-site", "nuestra oficina de Gavà", "Unsure"),                     # no word of a work mode
    ("On-site", "Located Remotely? N", "On-site"),                        # spaces are not compared
    ("On-site", "Horario flexible y teletrabajo", "Unsure"),
    ("On-site", "consultas presenciales de clientes", "Unsure"),          # said of the customers
    ("Hybrid", "Empleo presencial", "Unsure"),
    ("Hybrid", "Horario flexible y teletrabajo", "Unsure"),               # a benefit, with no share
    ("Hybrid", "un día de teletrabajo", "Hybrid"),
    ("Not clear", "Trabajo en remoto ... Empleo presencial", "Not clear"),
    ("Not clear", "Trabajo en remoto ... Puesto presencial", "Unsure"),
    ("Not clear", "Trabajo en remoto", "Unsure"),
    ("Not clear", "un día de teletrabajo ... Empleo presencial", "Hybrid"),
    ("Remote", "principalmente en remoto", "Hybrid"),
    ("On-site", None, "Unsure"),
    ("Not said", "", "Not said"),
])
def test_the_words_of_the_ad_say_its_work_mode(mode, words, expected):
    """S84"""
    ad = "Trabajo en **remoto** desde nuestra oficina de Gavà.\nLocated Remotely?N\nEmpleo presencial.\nHorario flexible y "
    ad += "teletrabajo. Ofrecemos un día de teletrabajo. Atender consultas presenciales de clientes, principalmente en remoto."
    assert decide_mode({"title": "Técnico", "location": "Gavà", "description": ad}, mode, words) == expected


@pytest.mark.parametrize("title, picked", [
    ("Cocinero/a", True),                              # no word of the keywords
    ("Contable", True),
    ("Técnico/a de mantenimiento", True),              # only general words
    ("Auxiliar de Clínica Dental", True),
    ("Personal de limpieza", True),
    ("Backend Engineer (m/f/d)", True),
    ("Recepcionista", False),
    ("Técnico/a de recursos humanos", False),
    ("Administrativo/a", False),                       # the other gender, the plural
    ("ADMINISTRATIVAS", False),
    ("Secretario de dirección", False),
    ("Gestor/a de nominas", False),                    # no accent
])
@pytest.mark.parametrize("remote", [0, 1])
def test_a_title_outside_the_search_is_picked(title, picked, remote):
    """S85.1: on-site or remote; a profile with no keyword picks none."""
    profile = {**PROFILE, "keywords": ["administrativa", "secretaria", "recepcionista", "auxiliar administrativo",
                                       "técnico de recursos humanos", "administrativo de personal", "gestión de nóminas"]}
    general = with_settings()["search_check"]["general_words"]
    job = {"title": title, "location": "Barcelona, Spain", "remote": remote}
    assert any(d.subject == SEARCH for d in doubts(job, profile, general)) is picked
    assert doubts(job, PROFILE, general) == []
