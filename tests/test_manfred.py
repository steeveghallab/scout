"""P449: manfred asks for its list once (every language gives the same jobs); a job's language is
the one Manfred gives for its ad, Spanish for an ad in both (its page shows the Spanish version);
an English ad on the job page is dropped for a Spanish-only profile. Fake site, no network."""
import json

import pytest
import requests

from conftest import with_settings
from discovery.sources.passive import manfred

ENGLISH_AD = ("Oferta sólo disponible en Inglés. We are looking for a Product Manager to join our team. "
              "You will work with the developers and you are responsible for the roadmap of our product.")


class _Urlopen:
    def __init__(self, data):
        self._data = data

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def read(self):
        return json.dumps(self._data).encode()


class _Page:
    status_code = 200
    headers = {"Content-Type": "text/html; charset=utf-8"}

    def __init__(self, ad):
        self.text = f"<html><body><main>{ad}</main></body></html>" if ad else "<html><body></body></html>"
        self.content = self.text.encode()

    def raise_for_status(self):
        pass


def run(offers, ads, languages, monkeypatch, tmp_path):
    """Manfred's list = `offers`; the job page of offer <id> holds ads[id] (None: no ad text).
    Returns (list requests made, {title: posting_language} of the jobs kept)."""
    lists = []

    def urlopen(req, **kwargs):
        lists.append(req.full_url)
        return _Urlopen(offers)

    monkeypatch.setattr(manfred.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(requests, "get", lambda url, **kwargs: _Page(ads[int(url.split("/")[-2])]))
    monkeypatch.setattr(manfred.ManfredSource, "_matches_profile", lambda self, job, profile: True)
    source = manfred.ManfredSource(with_settings({"cache_dir": str(tmp_path), "waits": {"pause_between_requests_seconds": 0}}))
    jobs = source.run({"_name": "SG_test", "languages": languages})
    return lists, {job["title"]: job["posting_language"] for job in jobs}


def offer(offer_id, title, languages):
    return {"id": offer_id, "slug": f"acme-{offer_id}", "position": title, "offerLanguages": languages}


def test_the_list_is_asked_for_once(monkeypatch, tmp_path):
    lists, _ = run([offer(1, "Product Manager", ["ES"])], {1: None}, ["es"], monkeypatch, tmp_path)
    assert len(lists) == 1


def test_with_no_ad_text_a_job_has_the_language_manfred_gives_for_its_ad(monkeypatch, tmp_path):
    offers = [offer(1, "English", ["EN"]), offer(2, "Both", ["EN", "ES"]), offer(3, "Spanish", ["ES"]),
              offer(4, "Not given", None)]
    _, kept = run(offers, dict.fromkeys(range(1, 5)), ["es"], monkeypatch, tmp_path)
    assert kept == {"English": "en", "Both": "es", "Spanish": "es", "Not given": None}


@pytest.mark.parametrize("languages, kept", [(["es"], {}), (["en", "es"], {"Product Manager": "en"})])
def test_an_english_ad_on_the_job_page_is_dropped_for_a_spanish_only_profile(languages, kept, monkeypatch,
                                                                               tmp_path):
    offers = [offer(1, "Product Manager", ["ES"])]   # Manfred's value is not what decides
    assert run(offers, {1: ENGLISH_AD}, languages, monkeypatch, tmp_path)[1] == kept
