import pytest

from discovery.place_check import Decision, decide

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
