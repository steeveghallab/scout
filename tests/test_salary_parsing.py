import pytest

from discovery.base import BaseSource


@pytest.mark.parametrize(
    "text,expected",
    [
        ("$70,000 - $90,000", (70000, 90000, "USD")),
        ("€40K-€60K", (40000, 60000, "EUR")),
        ("37 - 47 k€ brut annuel", (37000, 47000, "EUR")),
        ("£50,000/year", (50000, 50000, "GBP")),
        ("90000 EUR", (90000, 90000, "EUR")),
        ("100.000 - 120.000 €", (100000, 120000, "EUR")),  # EU thousands separator
        ("CHF 90'000 - 125'000", (90000, 125000, "CHF")),  # CH thousands separator
        ("50 000 - 75 000 €", (50000, 75000, "EUR")),  # FR plain-space separator
    ],
)
def test_parse_salary_range_known_formats(text, expected):
    assert BaseSource._parse_salary_range(text) == expected


@pytest.mark.parametrize("text", ["", None, "Competitive salary", "negotiable"])
def test_parse_salary_range_unparseable_never_guesses(text):
    assert BaseSource._parse_salary_range(text) == (None, None, None)


def test_parse_salary_range_single_number_used_as_both_bounds():
    assert BaseSource._parse_salary_range("€45000") == (45000, 45000, "EUR")


@pytest.mark.parametrize(
    "text,expected",
    [
        ("$35,3k- $52k", (35300, 52000, "USD")),  # remotive
        ("1,5k €", (1500, 1500, "EUR")),
        ("12,50 € / hora", (12, 12, "EUR")),
    ],
)
def test_parse_salary_range_decimal_comma(text, expected):
    assert BaseSource._parse_salary_range(text) == expected
