"""P350 (R9, §3): a remote job's applicants may live in its place and in each of its other places (the job page's
applicantLocationRequirements); the shared keep filter reads them all. Fake answer, no network."""
from conftest import with_settings
from discovery.sources.passive import ashby

PROFILE = {"locations": ["Barcelona, Spain", "Remote"], "languages": ["en"]}


def _job(location, others, workplace="Remote"):
    return {"id": location, "title": "Product Designer", "location": location, "workplaceType": workplace,
            "isRemote": workplace == "Remote", "secondaryLocations": [{"location": o} for o in others]}


def test_a_remote_job_is_kept_when_one_of_its_places_is_open_to_the_profile(tmp_path):
    source = ashby.AshbySource(with_settings({"cache_dir": str(tmp_path)}))
    jobs = [source.normalize(_job("Germany (remote)", ["Portugal (remote)", "Spain (remote)"])),
            source.normalize(_job("Germany (remote)", ["Portugal (remote)"])),
            source.normalize(_job("Germany", ["Spain"], workplace="OnSite"))]

    assert [job["location"] for job in jobs] == [
        "Germany (remote) - Portugal (remote) - Spain (remote)", "Germany (remote) - Portugal (remote)", "Germany"]
    assert [source._matches_profile(job, PROFILE) for job in jobs[:2]] == [True, False]
