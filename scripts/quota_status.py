"""
scripts/quota_status.py — show recorded API call usage per source/period.

This is a best-effort estimate based on each source's documented request
pattern (see the call recorded in scripts/run_jobs.py for adzuna), not exact
request-level metering — that would require instrumenting every plugin's own
HTTP calls individually. Only sources with a real, enforced quota are tracked
today; add more via db.record_api_call() as they become relevant.

Usage:
    python scripts/quota_status.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import db  # noqa: E402


def main() -> None:
    conn = db.get_connection()
    rows = conn.execute(
        "SELECT source, period_type, period_key, calls_used, quota_limit, last_updated "
        "FROM api_quota_usage ORDER BY source, period_key"
    ).fetchall()
    conn.close()

    if not rows:
        print("No API quota usage recorded yet — run scripts/run_jobs.py first.")
        return

    print(f"{'Source':<12} {'Period':<12} {'Used':>8} {'Limit':>8} {'%':>6}  Last updated")
    print("-" * 70)
    for r in rows:
        pct = f"{(r['calls_used'] / r['quota_limit'] * 100):.0f}%" if r["quota_limit"] else "?"
        flag = " ⚠" if r["quota_limit"] and r["calls_used"] / r["quota_limit"] > 0.8 else ""
        print(f"{r['source']:<12} {r['period_key']:<12} {r['calls_used']:>8,} "
              f"{r['quota_limit'] or '?':>8} {pct:>6}  {r['last_updated'][:19]}{flag}")


if __name__ == "__main__":
    main()
