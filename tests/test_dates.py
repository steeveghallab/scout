import sys
from datetime import date, datetime
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from discovery.dates import relative_date  # noqa: E402

TODAY = date(2026, 9, 29)


# Every phrasing seen in the sources' cached pages
@pytest.mark.parametrize("text, expected", [
    ("added 4 days ago", "2026-09-25"), ("added yesterday", "2026-09-28"), ("added today", "2026-09-29"),
    ("hace 3 días", "2026-09-26"), ("hace 1 día", "2026-09-28"), ("hace 1 mes", "2026-08-30"),
    ("hace 2 meses", "2026-07-31"), ("hace 5 horas", "2026-09-29"), ("hace 30 minutos", "2026-09-29"),
    ("hace una semana", "2026-09-22"),
    ("4d", "2026-09-25"), ("3w", "2026-09-08"), ("1mo", "2026-08-30"), ("Today", "2026-09-29"),
    ("Publié il y a 3 jours", "2026-09-26"), ("Publié aujourd'hui", "2026-09-29"), ("Publié hier", "2026-09-28"),
    ("Publié il y a 2 joursSoyez parmi les 10 premiers", "2026-09-27"),
    ("2 weeks ago", "2026-09-15"), ("Yesterday", "2026-09-28"), ("3 hours ago", "2026-09-29"),
    ("1 hour ago", "2026-09-29"), ("2 months ago", "2026-07-31"), ("a day ago", "2026-09-28"),
])
def test_relative_date(text, expected):
    assert relative_date(text, TODAY) == expected


@pytest.mark.parametrize("text, now, expected", [
    ("15 hours ago", datetime(2026, 9, 29, 11, 0), "2026-09-28"),   # posted the evening before
    ("6 hours ago", datetime(2026, 9, 29, 11, 0), "2026-09-29"),
    ("hace 30 minutos", datetime(2026, 9, 29, 0, 10), "2026-09-28"),
    ("added 4 days ago", datetime(2026, 9, 29, 23, 0), "2026-09-25"),
])
def test_relative_date_counts_hours_from_the_time_read(text, now, expected):
    assert relative_date(text, now) == expected


@pytest.mark.parametrize("text", ["", None, "Publié il y a plus de 30 jours", "30+ days ago", "Full-time"])
def test_relative_date_no_exact_day(text):
    assert relative_date(text, TODAY) is None
