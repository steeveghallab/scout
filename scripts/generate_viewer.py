"""
scripts/generate_viewer.py — build a self-contained job viewer for ONE profile from the Turso
database the run uses (src/turso_db.py).

Reads the jobs of the given profile from the database and embeds them as JSON directly inside a
single HTML file (viewer/scout_viewer_<profile>.html). Only that profile's jobs are in the file, so
it can be given to its owner without showing anyone else's jobs, stages or notes. No server, no
separate data file, no network access — just open the file in any browser. Job data never leaves
your machine. The page's own texts are in the profile's `viewer_language` (en, es; default en);
job content stays as published.

Re-run this any time you want the viewer to reflect the latest data (after
daily.py and/or set_job_stage.py). Overwrites the output file silently.

Usage:
    python scripts/generate_viewer.py --profile SG
"""

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import turso_db  # noqa: E402
from config import add_profile_argument, get_profile, load_config  # noqa: E402
from discovery.base import profile_slug  # noqa: E402

PROJECT_ROOT = Path(__file__).parent.parent
VIEWER_DIR = PROJECT_ROOT / "viewer"
TEMPLATE_PATH = VIEWER_DIR / "template.html"
VIEWER_LANGUAGES = ("en", "es")   # the page texts template.html has


def viewer_language(profile: dict) -> str:
    """The profile's `viewer_language` (en when absent). An unknown value is reported and English used."""
    lang = str(profile.get("viewer_language") or "en").strip().lower()
    if lang not in VIEWER_LANGUAGES:
        print(f"WARN: viewer_language '{lang}' has no page texts ({', '.join(VIEWER_LANGUAGES)}) — using en")
        return "en"
    return lang


def out_path(profile: str) -> Path:
    return VIEWER_DIR / f"scout_viewer_{profile_slug(profile)}.html"


def load_jobs(profile: str) -> list[dict]:
    conn = turso_db.connect()
    rows = conn.execute(
        "SELECT id, title, company_name, company_domain, url, location, remote, "
        "salary_min, salary_max, salary_currency, posting_language, date_posted, "
        "date_found, tags, description, apply_url, profile, stage, notes "
        "FROM jobs WHERE profile = ? ORDER BY date_found DESC",
        (profile,),
    ).fetchall()
    conn.close()

    jobs = []
    for r in rows:
        job = dict(r)
        if job.get("tags"):
            try:
                job["tags"] = json.loads(job["tags"])
            except (TypeError, json.JSONDecodeError):
                job["tags"] = []
        else:
            job["tags"] = []
        job["remote"] = bool(job["remote"])
        jobs.append(job)
    return jobs


def main() -> None:
    parser = argparse.ArgumentParser(description="Build the HTML job viewer of one profile.")
    add_profile_argument(parser, "Profile whose jobs go into the viewer")
    args = parser.parse_args()

    try:
        lang = viewer_language(get_profile(load_config(), args.profile))
    except (FileNotFoundError, ValueError) as e:
        print(f"ERROR: {e}")
        sys.exit(1)

    jobs = load_jobs(args.profile)
    if not jobs:
        print(f"No jobs of profile {args.profile} in the database — run "
              f"scripts/daily.py --profile {args.profile} first.")
        sys.exit(1)

    # The language goes in before the job data, so a job's text can never be changed by it.
    template = TEMPLATE_PATH.read_text(encoding="utf-8").replace("__LANG__", lang)
    data_json = json.dumps(jobs, ensure_ascii=False)
    # A job description containing a literal "</script" would otherwise close the
    # embedding <script> tag early and break the whole page — escape the slash so
    # it round-trips through JSON.parse() unchanged but can't terminate the tag.
    data_json = data_json.replace("</script", "<\\/script").replace("</Script", "<\\/Script")
    generated_at = datetime.now().strftime("%Y-%m-%d %H:%M")

    html = (template.replace("__JOBS_DATA__", data_json)
                    .replace("__GENERATED_AT__", generated_at)
                    .replace("__PROFILE__", args.profile.replace("<", "").replace(">", "")))

    VIEWER_DIR.mkdir(exist_ok=True)
    target = out_path(args.profile)
    target.write_text(html, encoding="utf-8")

    size_kb = target.stat().st_size / 1024
    print(f"Wrote {target} ({len(jobs):,} jobs of profile {args.profile}, page in {lang}, {size_kb:,.0f} KB)")
    print("Open it directly in a browser — no server needed.")


if __name__ == "__main__":
    main()
