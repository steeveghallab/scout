import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from discovery.work_mode import keep_hybrid, work_mode  # noqa: E402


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
    # nothing in the ad: the site's flag decides
    ("x", "", True, "remote"),
    ("x", "", False, None),
])
def test_work_mode(title, text, site_says_remote, expected):
    assert work_mode(title, text, site_says_remote) == expected


def test_keep_hybrid():
    assert keep_hybrid({"tags": ["hybrid", "Permanent position"]})
    assert not keep_hybrid({"tags": ["remote"]})
    assert not keep_hybrid({"tags": None})
