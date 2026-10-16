import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from discovery.sources.passive.collective_work import CollectiveWorkSource  # noqa: E402

# Card texts as the site shows them: pay (when given), contract, start (sometimes), place (when given),
# work mode, then the skills.
CARDS = [
    ("Equancy | Chef de projet métier VAD | Voir l'offre | 500 | Freelance / Contrat | Paris, France | Hybride"
     " | Expertises | Salesforce | Remote support | il y a 1 heure",
     "Paris, France (hybrid)", False, ["hybrid"], (500, 500, None)),
    ("LeHibou | Data Analytics Engineer | Voir l'offre | 500€ / jour | Freelance / Contrat"
     " | 93400 Saint-Ouen-sur-Seine, France | Télétravail | Expertises | GCP | il y a 2 heures",
     "Saint-Ouen-sur-Seine, France", True, [], (500, 500, "EUR")),
    ("Altinov | Consultant UX | Voir l'offre | 45 K€ à 75 K€ | CDI | Urgent | 92800 Puteaux, France"
     " | Hybride, Télétravail | Top Recruteur | Expertises | Figma",
     "Puteaux, France (hybrid)", False, ["hybrid"], (45000, 75000, "EUR")),
    ("Achil | Juriste | Voir l'offre | CDI | 79000 Niort, France | Sur site | il y a 17 minutes",
     "Niort, France", False, [], (None, None, None)),
    ("SHERPA | Apporteur d'affaires | Voir l'offre | Commission : 25 % de la commission | Freelance / Contrat"
     " | Télétravail | Expertises | Négociation",
     "Remote", True, [], (None, None, None)),
]


@pytest.mark.parametrize("card_text, location, remote, tags, salary", CARDS)
def test_collective_work_card_place_mode_pay(tmp_path, monkeypatch, card_text, location, remote, tags, salary):
    """The card's place, work mode (Télétravail alone = remote, any Hybride = hybrid) and pay are saved."""
    source = CollectiveWorkSource({"cache_dir": str(tmp_path)})
    monkeypatch.setattr(source, "_fetch_description", lambda url: "")
    job = source.normalize({"_url": "https://www.collective.work/jobs/fr/x-abcd", "_title": "Job",
                            "_company": "Co", "_external_id": "x-abcd", "_card_text": card_text})
    assert (job["location"], job["remote"], job["tags"]) == (location, remote, tags)
    assert (job["salary_min"], job["salary_max"], job["salary_currency"]) == salary
