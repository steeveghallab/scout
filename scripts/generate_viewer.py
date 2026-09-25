"""
scripts/generate_viewer.py — build a self-contained job viewer from data/scout.db.

Reads every job from the database (with its relevance score and matched keywords,
set by build_jobs_db.py) and embeds it as JSON directly inside a single
HTML file (viewer/scout_viewer.html). No server, no separate data file, no
network access — just open the file in any browser. Job data never leaves your
machine.

Re-run this any time you want the viewer to reflect the latest data (after
build_jobs_db.py and/or set_job_stage.py). Overwrites the output file silently.

Usage:
    python scripts/generate_viewer.py
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import db  # noqa: E402

PROJECT_ROOT = Path(__file__).parent.parent
VIEWER_DIR = PROJECT_ROOT / "viewer"
OUT_PATH = VIEWER_DIR / "scout_viewer.html"
TEMPLATE_PATH = VIEWER_DIR / "template.html"


def load_jobs() -> list[dict]:
    conn = db.get_connection()
    rows = conn.execute(
        "SELECT id, title, company_name, company_domain, url, location, remote, "
        "salary_min, salary_max, salary_currency, posting_language, date_posted, "
        "date_found, tags, description, apply_url, profile, stage, notes, "
        "relevance_score, matched_keywords "
        "FROM jobs ORDER BY COALESCE(relevance_score, 0) DESC, date_found DESC"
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
        try:
            job["matched_keywords"] = json.loads(job["matched_keywords"] or "[]")
        except (TypeError, json.JSONDecodeError):
            job["matched_keywords"] = []
        jobs.append(job)
    return jobs


def main() -> None:
    jobs = load_jobs()
    if not jobs:
        print("No jobs in data/scout.db — run scripts/build_jobs_db.py first.")
        sys.exit(1)

    if all(j["relevance_score"] is None for j in jobs):
        print("WARNING: no job has a relevance score yet — run scripts/build_jobs_db.py first. "
              "The viewer's default minimum relevance (1) will show no jobs until then.")

    template = TEMPLATE_PATH.read_text(encoding="utf-8")
    data_json = json.dumps(jobs, ensure_ascii=False)
    # A job description containing a literal "</script" would otherwise close the
    # embedding <script> tag early and break the whole page — escape the slash so
    # it round-trips through JSON.parse() unchanged but can't terminate the tag.
    data_json = data_json.replace("</script", "<\\/script").replace("</Script", "<\\/Script")
    from datetime import datetime
    generated_at = datetime.now().strftime("%Y-%m-%d %H:%M")

    html = template.replace("__JOBS_DATA__", data_json).replace("__GENERATED_AT__", generated_at)

    VIEWER_DIR.mkdir(exist_ok=True)
    OUT_PATH.write_text(html, encoding="utf-8")

    size_kb = OUT_PATH.stat().st_size / 1024
    print(f"Wrote {OUT_PATH} ({len(jobs):,} jobs, {size_kb:,.0f} KB)")
    print(f"Open it directly in a browser — no server needed.")


if __name__ == "__main__":
    main()
