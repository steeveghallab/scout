"""
scripts/quota_status.py — show recorded API call usage per source/period, added up over every Turso
database (src/storage/turso_db.py DATABASES: test and prod runs use the same API accounts), and the money spent
read from the database the run uses, with each profile's Apify spend today against its Apify day (fetch/apify.py).

This is a best-effort estimate based on each source's documented request
pattern (see the call recorded in scripts/run_jobs.py for adzuna), not exact
request-level metering — that would require instrumenting every plugin's own
HTTP calls individually. Only sources with a real, enforced quota are tracked
today; add more via db.record_api_call() as they become relevant.

Usage:
    python scripts/quota_status.py
"""

import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from storage import db  # noqa: E402
from storage import turso_db  # noqa: E402
from config import load_config  # noqa: E402
from fetch import apify  # noqa: E402


def _print_spend(conn, config: dict | None = None) -> None:
    """Money spent through paid services (Apify), per profile, for the current billing cycle, then each profile's
    spend today against its Apify day, then each source's against its share (apify.daily_usd, apify.shares, from
    `config`; '?' without it)."""
    latest = conn.execute(
        "SELECT account_month_usd, account_limit_usd, cycle_end FROM spend_log "
        "WHERE account_month_usd IS NOT NULL ORDER BY id DESC LIMIT 1"
    ).fetchone()
    if not conn.execute("SELECT 1 FROM spend_log LIMIT 1").fetchone():
        return
    # Everything recorded since the cycle that the latest reading belongs to. Cycles end on a day
    # given by the service; a cycle's start is the day after the previous cycle's end.
    cycle_end = latest["cycle_end"][:10] if latest and latest["cycle_end"] else None
    print("Money spent (Apify)")
    print(f"{'Profile':<14} {'Runs':>5} {'Jobs billed':>12} {'Spent $':>9}  Kind")
    print("-" * 52)
    where, args = ("WHERE cycle_end IS NULL OR substr(cycle_end, 1, 10) = ?", (cycle_end,)) if cycle_end else ("", ())
    for r in conn.execute(
        f"SELECT profile, COUNT(*) runs, COALESCE(SUM(jobs), 0) jobs, SUM(cost_usd) cost, "
        f"GROUP_CONCAT(DISTINCT cost_kind) kinds FROM spend_log {where} GROUP BY profile ORDER BY profile",
        args,
    ).fetchall():
        print(f"{r['profile']:<14} {r['runs']:>5} {r['jobs']:>12} {r['cost']:>9.4f}  {r['kinds']}")
    if latest:
        left = latest["account_limit_usd"] - latest["account_month_usd"]
        print(f"\nAccount this cycle: ${latest['account_month_usd']:.2f} of ${latest['account_limit_usd']:.2f} "
              f"(${left:.2f} left); resets after {cycle_end}")
    today = date.today().isoformat()
    profiles = (config or {}).get("profiles") or {}
    for (name,) in conn.execute("SELECT DISTINCT profile FROM spend_log WHERE service = 'apify' AND run_date = ? "
                                "ORDER BY profile", (today,)).fetchall():
        day = apify.daily_usd(profiles.get(name) or {}, config) if config else None
        print(f"Today {name}: ${db.get_spend(conn, name, 'apify', today):.4f} of "
              f"{f'${day:.2f}' if day is not None else '?'} a day")
        for (source,) in conn.execute("SELECT DISTINCT source FROM spend_log WHERE profile = ? AND service = 'apify' "
                                      "AND run_date = ? AND source IS NOT NULL ORDER BY source", (name, today)):
            print(f"  {source}: ${db.get_spend(conn, name, 'apify', today, source):.4f} of "
                  f"{f'${apify.share(config, source) * day:.2f}' if day is not None else '?'}")
    print("Only runs made through Scout are listed; the account figure is Apify's own.\n")


def _usage() -> list[dict]:
    """Calls per source and period, added up over every Turso database; the highest limit, the latest update."""
    usage: dict[tuple, dict] = {}
    for target in turso_db.DATABASES:
        conn = turso_db.connect(target=target)
        for r in conn.execute("SELECT source, period_key, calls_used, quota_limit, last_updated FROM api_quota_usage"):
            row = usage.setdefault((r["source"], r["period_key"]),
                                   {"source": r["source"], "period_key": r["period_key"], "calls_used": 0,
                                    "quota_limit": None, "last_updated": ""})
            row["calls_used"] += r["calls_used"]
            row["quota_limit"] = max(filter(None, (row["quota_limit"], r["quota_limit"])), default=None)
            row["last_updated"] = max(row["last_updated"], r["last_updated"])
        conn.close()
    return [usage[key] for key in sorted(usage)]


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # the Windows console's cp1252 has no "⚠"
    try:
        config = load_config()
    except Exception as e:
        print(f"WARN: config not read ({e}); daily budgets shown as ?")
        config = None
    conn = turso_db.connect()
    _print_spend(conn, config)
    conn.close()
    rows = _usage()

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
