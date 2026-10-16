import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from discovery.sources.passive import germantechjobs_de, swissdevjobs_ch  # noqa: E402

# A job card as the listing renders it: an <article> in an li role="listitem". The logo link goes
# to the company page on a highlighted card; the title link always goes to the job.
CARD = """
<li role="listitem"><div><article>
  <div><a href="{logo}" title="{title} job in Zurich"><img alt="{title}"/></a></div>
  <div><div>
    <div><div><a href="{job}" title="{title} job in Zurich"><div class="tw:font-bold">{title}</div></a></div>
      <span><div><button class="save-job-pill"><svg></svg><span class="save-job-pill-label">{save}</span></button></div></span></div>
    <div><div aria-label="salary" class="tw:desk:font-bold tw:text-salary">{salary}</div></div>
  </div>
  <div>
    <a href="{job}"><span>
      <span aria-label="org"><span aria-hidden="true" class="icon-building"></span>{company}</span>
      <span aria-label="address"><span aria-hidden="true" class="icon-map-marker"></span>{address}{remote}</span>
    </span></a>
    <div><a href="/jobs/Python/all">Python</a><a href="/jobs/Kubernetes/all">Kubernetes</a></div>
  </div></div>
</article></div></li>
"""


def _page(base, job_path, **card):
    item_list = {"@type": "ItemList", "itemListElement": [{"@type": "ListItem", "position": 1,
                                                           "url": base + job_path}]}
    return (f'<script type="application/ld+json">{json.dumps(item_list)}</script>'
            f'<div id="job-postings-inner-wrapper"><ul>{CARD.format(job=job_path, **card)}</ul></div>')


def _job(module, cls, page, tmp_path, monkeypatch):
    monkeypatch.setattr(module, "fetch_rendered", lambda url, timeout=None: page)
    source = cls({"cache_dir": str(tmp_path), "limits": {"max_pages_per_source": 1}})
    monkeypatch.setattr(source, "_fetch_description", lambda url: None)
    records = source.fetch({})
    assert len(records) == 1
    return source.normalize(records[0])


def test_germantechjobs_card_gives_title_company_salary_place_and_remote(tmp_path, monkeypatch):
    path = "/jobs/sustaind-GmbH-Senior-DevOps-Engineer-mfd"
    page = _page("https://germantechjobs.de", path, logo=path, title="Senior DevOps Engineer (m/f/d)",
                 save="Speichern", salary="60.000 - 85.000 €", company="sustaind GmbH",
                 address="Obernstraße 50, Bielefeld", remote='<span class="tw:font-bold">+ Remote (DE)</span>')
    job = _job(germantechjobs_de, germantechjobs_de.GermanTechJobsSource, page, tmp_path, monkeypatch)
    assert job["url"] == "https://germantechjobs.de" + path
    assert job["title"] == "Senior DevOps Engineer (m/f/d)"
    assert job["company_name"] == "sustaind GmbH"
    assert (job["salary_min"], job["salary_max"], job["salary_currency"]) == (60000, 85000, "EUR")
    assert job["location"] == "Obernstraße 50, Bielefeld"
    assert job["remote"] is True
    assert job["tags"] == ["Python", "Kubernetes"]


def test_swissdevjobs_highlighted_card_job_link_comes_from_the_title(tmp_path, monkeypatch):
    path = "/jobs/OnlineDoctor-AG-Senior-Systems-Administrator-80-100-fmd"
    page = _page("https://swissdevjobs.ch", path, logo="/companies/onlinedoctor-ag",
                 title="Senior Systems Administrator 80-100% (f/m/d)", save="Save",
                 salary="CHF 90'000 - 110'000", company="OnlineDoctor AG",
                 address="Waisenhaustrasse, St. Gallen", remote="")
    job = _job(swissdevjobs_ch, swissdevjobs_ch.SwissDevJobsSource, page, tmp_path, monkeypatch)
    assert job["url"] == "https://swissdevjobs.ch" + path
    assert job["title"] == "Senior Systems Administrator 80-100% (f/m/d)"
    assert job["company_name"] == "OnlineDoctor AG"
    assert (job["salary_min"], job["salary_max"], job["salary_currency"]) == (90000, 110000, "CHF")
    assert job["location"] == "Waisenhaustrasse, St. Gallen"
    assert job["remote"] is False
