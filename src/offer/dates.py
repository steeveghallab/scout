"""A job's publication date as an ISO date, from what a site shows:

- `relative_date(text)` — relative text ("added 4 days ago", "hace 3 meses", "Publié hier", "4d",
  "Today"), English, Spanish and French. Minutes and hours are counted back from the time the page
  was read ("15 hours ago" at 11:00 is the day before); a month counts as 30 days. "More than N days"
  ("plus de 30 jours", "30+ days") gives no exact day → None.
- `date_value(value)` — a date value in the formats sites use (ISO, day first, RFC 2822, JavaScript,
  Unix seconds or milliseconds).
- `page_posted_date(html, fields)` — the date a job page declares about itself (JSON-LD, page data).
- `page_description(html)` — the ad text of the same JSON-LD JobPosting (the job-page loader's last
  resort for pages that render their text with JavaScript).
- `page_salary(html)` — the pay of the same JSON-LD JobPosting (`baseSalary`).
- `page_job_data(html)` — the job's own data on its page, whole: that JobPosting, else its microdata element.
"""

import json
import re
from datetime import date, datetime, time, timedelta, timezone
from email.utils import parsedate_to_datetime

_NUM = r"(\d+|an?|one|una?|une)"
_UNITS = [   # (pattern, length of one unit)
    (r"min(?:ute)?s?|minutos?", timedelta(minutes=1)),
    (r"h(?:ou)?rs?|hours?|horas?|heures?", timedelta(hours=1)),
    (r"d[ií]as?|days?|jours?", timedelta(days=1)),
    (r"weeks?|semanas?|semaines?", timedelta(weeks=1)),
    (r"months?|mes(?:es)?|mois", timedelta(days=30)),
    (r"years?|a[nñ]os?|ans?", timedelta(days=365)),
]
# No boundary after the unit: sites glue texts together ("il y a 2 joursSoyez parmi…").
_LONG_RE = re.compile(rf"\b{_NUM}\s+({'|'.join(u for u, _ in _UNITS)})", re.I)
_SHORT_RE = re.compile(r"\b(\d+)\s?(mo|min|h|d|w|y)\b", re.I)   # "4d", "2w", "3h", "1mo"
_SHORT_UNITS = {"min": timedelta(minutes=1), "h": timedelta(hours=1), "d": timedelta(days=1),
                "w": timedelta(weeks=1), "mo": timedelta(days=30), "y": timedelta(days=365)}
_TODAY_RE = re.compile(r"\b(today|just now|now|aujourd|hoy|ahora|heute)", re.I)
_YESTERDAY_RE = re.compile(r"\b(yesterday|hier|ayer|gestern)\b", re.I)
_OPEN_ENDED_RE = re.compile(r"\b(plus de|more than|over|m[aá]s de)\b|\d+\s?\+", re.I)


def relative_date(text: str | None, now: datetime | date | None = None) -> str | None:
    """Local ISO date the text points to, counted back from `now` (when the page was read; default:
    the local time now; a date alone counts as its midday). None when the text gives no exact day."""
    text = (text or "").strip()
    if not text:
        return None
    if now is None:
        now = datetime.now()
    elif not isinstance(now, datetime):
        now = datetime.combine(now, time(12))
    if _OPEN_ENDED_RE.search(text):
        return None
    if _YESTERDAY_RE.search(text):
        return (now - timedelta(days=1)).date().isoformat()
    m = _LONG_RE.search(text)
    if m:
        n = int(m.group(1)) if m.group(1).isdigit() else 1
        unit = next(length for pattern, length in _UNITS if re.fullmatch(pattern, m.group(2), re.I))
        return (now - n * unit).date().isoformat()
    m = _SHORT_RE.search(text)
    if m:
        return (now - int(m.group(1)) * _SHORT_UNITS[m.group(2).lower()]).date().isoformat()
    if _TODAY_RE.search(text):
        return now.date().isoformat()
    return None


_MONTHS = "jan feb mar apr may jun jul aug sep oct nov dec".split()


def date_value(value) -> str | None:
    """ISO date from the formats sites use for a publication date: ISO ("2026-09-25T10:51:15Z"),
    day first ("01/09/2026", "25.09.2026"), RFC 2822 ("Sun, 27 Sep 2026 07:41:46 GMT"), JavaScript
    ("Fri Sep 25 2026 03:35:41 GMT+0000 (…)"), Unix seconds or milliseconds. None otherwise."""
    if value is None or value == "":
        return None
    if isinstance(value, (int, float)) or (isinstance(value, str) and value.strip().isdigit()):
        n = float(value)
        if n > 1e11:
            n /= 1000                                 # milliseconds
        if not 946684800 <= n <= 4102444800:          # 2000–2100: anything else is not a date
            return None
        return datetime.fromtimestamp(n, tz=timezone.utc).date().isoformat()
    text = str(value).strip()
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", text)
    if m:
        return m.group(0)
    m = re.match(r"(\d{1,2})[/.](\d{1,2})[/.](\d{4})\b", text)
    if m:
        try:
            return date(int(m.group(3)), int(m.group(2)), int(m.group(1))).isoformat()
        except ValueError:
            return None
    m = re.match(r"(?:[A-Za-z]{3},?\s+)?([A-Za-z]{3})\s+(\d{1,2})\s+(\d{4})\b", text)   # JavaScript
    if m and m.group(1).lower() in _MONTHS:
        return date(int(m.group(3)), _MONTHS.index(m.group(1).lower()) + 1, int(m.group(2))).isoformat()
    try:
        return parsedate_to_datetime(text).date().isoformat()                           # RFC 2822
    except (TypeError, ValueError, IndexError):
        return None


def _job_postings(html: str):
    """Every JSON-LD object of @type JobPosting in the page, nested ones included."""
    for block in re.findall(r'<script[^>]*application/ld\+json[^>]*>(.*?)</script>', html, re.S | re.I):
        try:
            stack = [json.loads(block, strict=False)]
        except ValueError:
            continue
        while stack:
            node = stack.pop()
            if isinstance(node, list):
                stack.extend(node)
            elif isinstance(node, dict):
                if "JobPosting" in str(node.get("@type")):
                    yield node
                stack.extend(v for v in node.values() if isinstance(v, (dict, list)))


# Generated style rules some sites leak into the ad text (hellowork: ".css-11k7fwb{display:…}",
# ".chakra-ui-dark .css-x:not([data-theme]),[data-theme=dark] .css-x{--badge-bg:rgba(…);}"):
# CSS selector pieces only (.class, #id, [attr], :pseudo(…), * > + ~ ,), then a {…} block holding a
# "property:value". Plain sentences ("acme.com. Version 2.0 {beta}") are not made of those pieces.
_CSS_SELECTOR_PIECE = r"(?:[.#][a-zA-Z][\w-]*|\[[^\]<>{}]*\]|::?[a-zA-Z][\w-]*(?:\([^)<>{}]*\))?|[*>+~,])"
_CSS_RULE_RE = re.compile(rf"{_CSS_SELECTOR_PIECE}(?:\s*{_CSS_SELECTOR_PIECE})*\s*\{{[^{{}}]*:[^{{}}]*\}}")


def page_work_place(html: str | None) -> dict:
    """Where the job page's JSON-LD JobPosting says the work happens: {"remote": jobLocationType
    TELECOMMUTE, "countries": applicantLocationRequirements names, "city", "region", "country": jobLocation
    address}. Empty dict when the page has no JobPosting."""
    for posting in _job_postings(html or ""):
        reqs = posting.get("applicantLocationRequirements") or []
        places = posting.get("jobLocation") or []
        address = next((p.get("address") for p in (places if isinstance(places, list) else [places])
                        if isinstance(p, dict) and isinstance(p.get("address"), dict)), {}) or {}
        country = address.get("addressCountry")
        return {
            "remote": "TELECOMMUTE" in str(posting.get("jobLocationType") or "").upper(),
            "countries": [r.get("name") for r in (reqs if isinstance(reqs, list) else [reqs])
                          if isinstance(r, dict) and r.get("name")],
            "city": address.get("addressLocality") or None,
            "region": address.get("addressRegion") or None,
            "country": (country.get("name") if isinstance(country, dict) else country) or None,
        }
    return {}


def page_description(html: str | None) -> str | None:
    """The ad text (HTML) of the job page's JSON-LD JobPosting, when it has one, without the
    style rules some sites leak into it."""
    for posting in _job_postings(html or ""):
        if isinstance(posting.get("description"), str) and posting["description"].strip():
            return _CSS_RULE_RE.sub("", posting["description"])
    return None


def page_salary(html: str | None) -> dict:
    """The pay the job page's JSON-LD JobPosting declares (`baseSalary`), as the page writes it:
    {"min", "max", "currency", "unit"} ("unit": its unitText, e.g. "YEAR", "HOUR"). Empty dict when the
    page declares none."""
    for posting in _job_postings(html or ""):
        salary = posting.get("baseSalary")
        if not isinstance(salary, dict):
            continue
        value = salary.get("value")
        if isinstance(value, (int, float)):
            value = {"minValue": value, "maxValue": value}
        value = value if isinstance(value, dict) else {}
        return {"min": value.get("minValue"), "max": value.get("maxValue"), "currency": salary.get("currency"),
                "unit": value.get("unitText")}
    return {}


def page_job_data(html: str | None) -> dict | str | None:
    """The job's own data on its page, as the page writes it: its first JSON-LD JobPosting, else the HTML of its
    schema.org JobPosting microdata element (jobfluent); None when the page has neither."""
    for posting in _job_postings(html or ""):
        return posting
    from bs4 import BeautifulSoup

    element = BeautifulSoup(html or "", "lxml").find(attrs={"itemtype": lambda t: t and "schema.org/JobPosting" in t})
    return str(element) if element else None


def page_posted_date(html: str | None, fields: tuple[str, ...] = ()) -> str | None:
    """Publication date a job page declares about itself: the JobPosting `datePosted` of its JSON-LD,
    else a `"datePosted": "…"` field anywhere in the page's data (e.g. a framework's embedded JSON),
    else a microdata `<meta itemprop="datePosted" content="…">` tag,
    else the first of `fields` (a source's own name for it, e.g. "publishedAt") found in the page."""
    if not html:
        return None
    for posting in _job_postings(html):
        if date_value(posting.get("datePosted")):
            return date_value(posting.get("datePosted"))
    m = re.search(r'itemprop="datePosted"[^>]*?content="([^"]{6,60})"', html)
    if m and date_value(m.group(1)):
        return date_value(m.group(1))
    for field in ("datePosted",) + tuple(fields):
        m = re.search(rf'"{re.escape(field)}"\s*:\s*"([^"]{{6,60}})"', html)
        if m and date_value(m.group(1)):
            return date_value(m.group(1))
    return None
