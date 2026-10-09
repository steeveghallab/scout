"""
scripts/migrate_to_convex.py — export data/scout.db to one JSONL file per table, the form `npx convex import`
loads (convex/schema.ts), load each file into the dev deployment of `.env.local`, replacing the table, then print
each profile's job count and each table's row count in scout.db and in Convex: OK or MISMATCH.

Each row becomes one line: a NULL column is left out, `remote` 0/1 becomes false/true, the SQLite `id` is
dropped, non-ASCII characters are written escaped. The database is opened read-only. It stops, writing nothing, when pipeline_history has rows: their
job_id points at SQLite ids, which Convex replaces with its own. It stops, importing nothing, when
CONVEX_DEPLOY_KEY is set: that key overrides `.env.local` and can point at production.

Usage:
    python scripts/migrate_to_convex.py   # SCOUT_DB_PATH, when set, points it at another database
"""

import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import db  # noqa: E402

TABLES = ["jobs", "pipeline_history", "api_quota_usage", "source_runs", "spend_log"]
NO_PROFILE = "no profile"  # same key as convex/migration.ts
PROJECT_ROOT = Path(__file__).parent.parent


def export(db_path: Path, out_dir: Path) -> dict:
    """Write <table>.jsonl for each table into out_dir; return each table's line count."""
    conn = sqlite3.connect(f"file:{Path(db_path).as_posix()}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    history = conn.execute("SELECT COUNT(*) FROM pipeline_history").fetchone()[0]
    if history:
        conn.close()
        raise SystemExit(f"STOPPED: pipeline_history has {history} rows; their job_id would need the new "
                         f"Convex ids. Nothing was written.")
    out_dir.mkdir(parents=True, exist_ok=True)
    counts = {}
    for table in TABLES:
        counts[table] = 0
        with open(out_dir / f"{table}.jsonl", "w", encoding="utf-8", newline="\n") as f:
            for row in conn.execute(f"SELECT * FROM {table}"):
                doc = {k: row[k] for k in row.keys() if k != "id" and row[k] is not None}
                if table == "jobs" and "remote" in doc:
                    doc["remote"] = bool(doc["remote"])
                # ASCII only: a U+2028 in a description would otherwise split the line for a line reader.
                f.write(json.dumps(doc) + "\n")
                counts[table] += 1
    conn.close()
    return counts


def local_counts(db_path: Path) -> dict:
    """Each profile's job count and each other table's row count, in the shape migration:counts returns."""
    conn = sqlite3.connect(f"file:{Path(db_path).as_posix()}?mode=ro", uri=True)
    counts = {"jobs": dict(conn.execute(
        "SELECT COALESCE(NULLIF(profile, ''), ?), COUNT(*) FROM jobs GROUP BY 1", (NO_PROFILE,)).fetchall())}
    for table in TABLES[1:]:
        counts[table] = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
    conn.close()
    return counts


def npx(args: list, capture: bool = False) -> str:
    """Run `npx convex <args>` from the project folder (its .env.local names the deployment); return stdout."""
    result = subprocess.run([shutil.which("npx") or "npx", "convex", *args], cwd=PROJECT_ROOT, check=True,
                            text=True, encoding="utf-8", stdout=subprocess.PIPE if capture else None)
    return result.stdout or ""


def compare(local: dict, remote: dict) -> list:
    """One line per profile and table: count in scout.db, count in Convex, OK or MISMATCH (- = missing)."""
    pairs = [(f"jobs {p}", local["jobs"].get(p), remote.get("jobs", {}).get(p))
             for p in sorted(set(local["jobs"]) | set(remote.get("jobs", {})))]
    pairs += [(t, local.get(t), remote.get(t)) for t in TABLES[1:]]
    return [f"{name}: scout.db {'-' if a is None else a}, Convex {'-' if b is None else b}  "
            f"{'OK' if a is not None and a == b else 'MISMATCH'}" for name, a, b in pairs]


def migrate(db_path: Path) -> int:
    if os.environ.get("CONVEX_DEPLOY_KEY"):
        raise SystemExit("STOPPED: CONVEX_DEPLOY_KEY is set; it overrides .env.local and can point at production. "
                         "Nothing was imported.")
    out_dir = Path(tempfile.mkdtemp(prefix="scout_convex_"))
    counts = export(db_path, out_dir)
    print(f"Exported {db_path} -> {out_dir}")
    for table, n in counts.items():
        print(f"  {table}.jsonl: {n} lines")
    for table in TABLES:
        npx(["import", "--table", table, "--replace", "-y", str(out_dir / f"{table}.jsonl")])
    remote = json.loads(npx(["run", "migration:counts"], capture=True))
    for line in compare(local_counts(db_path), remote):
        print(f"  {line}")
    return 0


def main() -> int:
    return migrate(db.DB_PATH)


if __name__ == "__main__":
    sys.exit(main())
