import json
from datetime import date, datetime

import pytest

from discovery.dates import page_description, page_salary, relative_date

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


def _ld(description):
    return ('<script type="application/ld+json">{"@type": "JobPosting", "description": %s}</script>'
            % json.dumps(description))


@pytest.mark.parametrize("sent, expected", [
    # hellowork leaks generated style rules into its JSON-LD ad text
    ("Taux journalier :< à 600€ .css-11k7fwb{display:inline-block;white-space:nowrap;}Cette offre",
     "Taux journalier :< à 600€ Cette offre"),
    ("Paris .chakra-ui-dark .css-74lrwu *{-webkit-transition:.1s ease-in-out fill;fill:var(--x);}Fin", "Paris Fin"),
    (".chakra-ui-dark .css-11k7fwb:not([data-theme]),[data-theme=dark] .css-11k7fwb:not([data-theme]),"
     ".css-11k7fwb[data-theme=dark]{--badge-bg:rgba(226, 243, 232, 0.16);--badge-color:var(--c);}Cette offre",
     "Cette offre"),
    # normal ad text with dots and braces stays as it is
    ("Contact: jobs@acme.com. Version 2.0 {beta}", "Contact: jobs@acme.com. Version 2.0 {beta}"),
    ("Visit acme.com for info. Salary {negotiable}", "Visit acme.com for info. Salary {negotiable}"),
])
def test_page_description_drops_leaked_css_only(sent, expected):
    assert page_description(_ld(sent)) == expected


@pytest.mark.parametrize("text", ["", None, "Publié il y a plus de 30 jours", "30+ days ago", "Full-time"])
def test_relative_date_no_exact_day(text):
    assert relative_date(text, TODAY) is None


@pytest.mark.parametrize("posting, expected", [
    ({"baseSalary": {"currency": "GBP", "value": {"minValue": 14, "maxValue": 14, "unitText": "HOUR"}}},
     {"min": 14, "max": 14, "currency": "GBP", "unit": "HOUR"}),
    ({"baseSalary": {"currency": "EUR", "value": 50000}}, {"min": 50000, "max": 50000, "currency": "EUR", "unit": None}),
    ({"baseSalary": "Competitive"}, {}),
    ({}, {}),
])
def test_page_salary_reads_the_job_postings_pay(posting, expected):
    """P444: the pay a job page's JSON-LD JobPosting declares (baseSalary), as the page writes it."""
    html = '<script type="application/ld+json">%s</script>' % json.dumps({"@type": "JobPosting", **posting})
    assert page_salary(html) == expected
