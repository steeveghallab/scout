"""S2: a job whose detected language is not in the profile's languages is dropped; a job whose
language cannot be detected is kept; a profile with no languages stops the run. Fake source, no
network."""
import pytest

from conftest import with_settings
from discovery.base import BaseSource
from discovery.language import profile_languages

ADS = {
    "German": "Wir suchen einen Scrum Master für unser Team. Du arbeitest mit den Entwicklern und bist "
              "für die Planung zuständig, wir bieten dir eine flexible Arbeit.",
    "English": "We are looking for a Scrum Master to join our team. You will work with the developers "
               "and you are responsible for the planning of our releases.",
    "Catalan": "Busquem un Scrum Master per al nostre equip. Treballaràs amb els desenvolupadors i seràs "
               "responsable de la planificació, oferim feina flexible.",
    "Spanish": "Buscamos un Scrum Master para nuestro equipo. Trabajarás con los desarrolladores y serás "
               "responsable de la planificación, ofrecemos trabajo flexible.",
    "Title only": None,
}


class _Ads(BaseSource):
    """One job per ad of ADS; the site says every job is German (a site's own value, not detected)."""

    def fetch(self, profile):
        return [{"title": name} for name in ADS]

    def normalize(self, raw):
        return {"title": raw["title"], "external_id": raw["title"], "company_name": "Acme",
                "url": f"https://site.com/{raw['title']}", "description": ADS[raw["title"]],
                "posting_language": "de"}

    def _matches_profile(self, normalized, profile):
        return True


def kept(languages):
    return [job["title"] for job in _Ads(with_settings({"cache_dir": "unused"})).run({"_name": "SG_test", "languages": languages})]


def test_a_job_in_a_language_the_profile_does_not_list_is_dropped():
    assert kept(["en", "fr", "es"]) == ["English", "Spanish", "Title only"]


def test_with_spanish_only_english_and_catalan_are_dropped_too():
    assert kept(["es"]) == ["Spanish", "Title only"]


def test_a_job_whose_language_cannot_be_detected_is_kept_whatever_the_site_says():
    assert "Title only" in kept(["en"])


@pytest.mark.parametrize("profile", [{"_name": "X"}, {"_name": "X", "languages": []}])
def test_a_profile_with_no_languages_stops_the_run(profile):
    with pytest.raises(ValueError, match="languages"):
        profile_languages(profile)
