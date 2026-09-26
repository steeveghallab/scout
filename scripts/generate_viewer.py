"""
scripts/generate_viewer.py — build a self-contained job viewer for ONE profile from data/scout.db.

Reads the jobs of the given profile from the database and embeds them as JSON directly inside a
single HTML file (viewer/scout_viewer_<profile>.html). Only that profile's jobs are in the file, so
it can be given to its owner without showing anyone else's jobs, stages or notes. No server, no
separate data file, no network access — just open the file in any browser. Job data never leaves
your machine.

Re-run this any time you want the viewer to reflect the latest data (after
build_jobs_db.py and/or set_job_stage.py). Overwrites the output file silently.

Usage:
    python scripts/generate_viewer.py --profile SG
"""

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import db  # noqa: E402
from config import add_profile_argument  # noqa: E402
from discovery.base import profile_slug  # noqa: E402

PROJECT_ROOT = Path(__file__).parent.parent
VIEWER_DIR = PROJECT_ROOT / "viewer"
TEMPLATE_PATH = VIEWER_DIR / "template.html"


def out_path(profile: str) -> Path:
    return VIEWER_DIR / f"scout_viewer_{profile_slug(profile)}.html"


def load_jobs(profile: str) -> list[dict]:
    conn = db.get_connection()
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

    jobs = load_jobs(args.profile)
    if not jobs:
        print(f"No jobs of profile {args.profile} in the database — run "
              f"scripts/build_jobs_db.py --profile {args.profile} first.")
        sys.exit(1)

    template = TEMPLATE_PATH.read_text(encoding="utf-8")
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
    print(f"Wrote {target} ({len(jobs):,} jobs of profile {args.profile}, {size_kb:,.0f} KB)")
    print("Open it directly in a browser — no server needed.")


if __name__ == "__main__":
    main()
