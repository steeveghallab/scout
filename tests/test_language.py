"""S71: a job asking for a language the profile does not speak (`spoken_languages`, absent = `languages`) is
dropped: its title names it, or a part of its description says it is required; a language named as a plus is not
asked. Fake source, no network."""
import pytest

from conftest import DummySource, with_settings
from discovery.base import OTHER_LANGUAGE_ASKED, BaseSource
from discovery.language import asked_languages, detect_language, spoken_languages

COLOMBIANA = {"_name": "colombiana_test", "languages": ["es"], "spoken_languages": ["es"]}
SG = {"_name": "SG_test", "languages": ["en", "fr", "es"], "spoken_languages": ["en", "fr", "es"]}
OFFER = "Buscamos una persona para nuestro equipo de oficina en Barcelona, con experiencia en tareas administrativas."


class _Ad(BaseSource):
    """One job: `title` and `description`."""

    def __init__(self, title, description):
        super().__init__(with_settings({"cache_dir": "unused"}))
        self.ad = (title, description)

    def fetch(self, profile):
        return [{"title": self.ad[0]}]

    def normalize(self, raw):
        return {"title": self.ad[0], "external_id": "1", "company_name": "Acme", "url": "https://site.com/1",
                "description": self.ad[1]}

    def _matches_profile(self, normalized, profile):
        return True


def kept(profile, title, description=OFFER):
    return bool(_Ad(title, description).run(profile))


@pytest.mark.parametrize("profile, title, description", [
    (COLOMBIANA, "Administrativo/a comercial con alto nivel ingles", OFFER),
    (COLOMBIANA, "Recepcionista con Catalán e inglés nivel C1", OFFER),
    (COLOMBIANA, "Administrativo/a", OFFER + "\nRequisitos:\n- Inglés imprescindible.\n- Office."),
    (COLOMBIANA, "Administrativo/a", OFFER + "\nSe requiere un nivel alto de inglés y de Excel."),
    (COLOMBIANA, "Administrativo/a", OFFER + "\nImprescindible inglés C1, se valorará el catalán."),
    (SG, "Product Manager", "We are looking for a Product Manager to join our team.\nFluent German is required."),
    (SG, "Product Manager - Dutch speaking", "We are looking for a Product Manager to join our team."),
])
def test_a_job_asking_for_a_language_the_profile_does_not_speak_is_dropped(profile, title, description):
    assert not kept(profile, title, description)


@pytest.mark.parametrize("profile, title, description", [
    (COLOMBIANA, "Administrativo/a", OFFER),
    (COLOMBIANA, "Administrativo/a", OFFER + "\nSe valorará inglés."),
    (COLOMBIANA, "Administrativo/a", OFFER + "\nImprescindible castellano, inglés valorable."),
    (COLOMBIANA, "Administrativo/a", "Empresa catalana con más de 20 años busca administrativo/a.\n"
                                     "Requisitos: experiencia mínima de 2 años."),
    (COLOMBIANA, "Auxiliar administrativo (inglés valorable)", OFFER),
    (COLOMBIANA, "Administrativo/a", OFFER + "\nSe valorará el conocimiento del inglés y el dominio de Excel."),
    (COLOMBIANA, "Administrativo/a", OFFER + "\nInglés no imprescindible, aunque se valorará positivamente."),
    (COLOMBIANA, "Administrativo/a", OFFER + "\nValorable nivel de inglés B2 o superior."),
    (SG, "Product Manager", "We are looking for a Product Manager to join our team.\n"
                            "Fluent English and French required. German is a plus."),
])
def test_a_job_asking_for_no_language_or_one_the_profile_speaks_or_one_as_a_plus_is_kept(profile, title, description):
    assert kept(profile, title, description)


def test_the_drop_is_counted_as_asks_for_another_language():
    source = _Ad("Recepcionista con inglés", OFFER)
    source.run(COLOMBIANA)
    assert source.dropped == {OTHER_LANGUAGE_ASKED: 1}


def test_spoken_languages_absent_are_the_profile_languages():
    assert spoken_languages({"_name": "X", "languages": ["en", "es"]}) == ["en", "es"]
    assert spoken_languages({"_name": "X", "languages": ["es"], "spoken_languages": ["es", "en"]}) == ["es", "en"]
    assert kept({"_name": "X", "languages": ["es"], "spoken_languages": ["es", "en"]}, "Recepcionista con inglés")


def test_asked_languages_reads_names_in_any_case_and_accent():
    assert asked_languages("RECEPCIONISTA CON INGLÉS", None) == {"en"}
    assert asked_languages("Administrativo", "Nivel de francés: C1.\nAlemán valorable.") == {"fr"}


@pytest.mark.parametrize("line", [
    "* català (parlat Superior, escrit Superior)",
    "* català (parlat Mitjà, escrit Mitjà)",
    "Català i castellà parlat i escrit.",
    "Nivell alt de català.",
    "Catalán hablado y escrito.",
])
def test_a_language_with_its_spoken_or_written_level_is_asked(line):
    description = f"{OFFER}\nRequisitos:\n{line}"
    assert "ca" in asked_languages("Administrativo/a", description)
    assert not kept(COLOMBIANA, "Administrativo/a", description)
    assert kept({**COLOMBIANA, "spoken_languages": ["es", "ca"]}, "Administrativo/a", description)


@pytest.mark.parametrize("line", [
    "Es valorarà català parlat i escrit.",
    "Desitjable nivell alt de català.",
    "Nivell mitjà de català preferiblement.",
    "Català escrit: es considerarà un avantatge.",
])
def test_a_language_with_its_level_named_as_a_plus_in_catalan_is_not_asked(line):
    assert asked_languages("Administrativo/a", f"{OFFER}\n{line}") == set()
    assert kept(COLOMBIANA, "Administrativo/a", f"{OFFER}\n{line}")


_CATALAN_LIST = ("* Experiència 4 anys amb els programes de gestió comptable i coneixements sòlids del Pla General "
                 "Comptable.\n* Coneixements de fiscalitat i gestió dels impostos per a empreses del sector.\n"
                 "* Capacitat de coordinació amb els diferents departaments i interlocutors.")


def test_an_ad_with_its_requirements_in_another_language_is_read_in_its_own():
    title, description = "Técnico/a contable", f"{OFFER}\n\n{_CATALAN_LIST}"
    assert detect_language(f"{title}\n{description}", 3) == "ca"
    assert [job["posting_language"] for job in _Ad(title, description).run(COLOMBIANA)] == ["es"]
    assert not kept(COLOMBIANA, title, f"{description}\n* català (parlat Superior, escrit Superior)")


@pytest.mark.parametrize("profile, title, description", [
    (COLOMBIANA, "Auxiliar administratiu/va", "Busquem una persona amb experiència per al nostre equip, que treballi "
                                              f"amb els clients i els proveïdors.\n\n{_CATALAN_LIST}"),
    (SG, "Digital Project Manager",            # an English company text, then the job in Dutch
     "We are one of the top companies in the Benelux and our mission is to give waste a second life.\n"
     "* Innovation\n"
     "Krijg je energie van nieuwe technologieën? Dan is deze uitdaging bij ons misschien iets voor jou. "
     "Om onze activiteiten te verbeteren zetten we in op het werk van onze mensen, en wij zijn op zoek naar een "
     "collega met ervaring die niet bang is voor een uitdaging."),
])
def test_an_ad_whose_job_is_described_in_another_language_is_dropped(profile, title, description):
    assert not kept(profile, title, description)


THREE_WORDS = "Buscamos con experiencia"


@pytest.mark.parametrize("min_words, language", [(3, "es"), (4, None)])
def test_an_ad_s_language_needs_the_configured_number_of_words(min_words, language, tmp_path):
    """S14: limits.language_min_words, for a plugin's own text and for an ad's title and description."""
    source = DummySource(with_settings({"cache_dir": str(tmp_path), "limits": {"language_min_words": min_words}}))
    assert source._detect_language(THREE_WORDS) == language
    assert source._ad_language({"title": THREE_WORDS, "description": ""}, COLOMBIANA) == language
