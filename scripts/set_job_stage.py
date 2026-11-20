"""
scripts/set_job_stage.py — move a job to a new pipeline stage in the Turso database the run uses
(src/turso_db.py).

Stages: Saved -> Applied -> Interview -> Offer -> Rejected (any transition allowed,
not just forward — you can move a job back to Applied if a rejection is undone, etc.)

Find the job's id first with scripts/query_jobs.py.

Usage:
    python scripts/set_job_stage.py <job_id> <stage>

Example:
    python scripts/set_job_stage.py 42 Applied
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import db  # noqa: E402
import turso_db  # noqa: E402


def main() -> None:
    if len(sys.argv) != 3:
        print(__doc__)
        print(f"Valid stages: {', '.join(db.STAGES)}")
        sys.exit(1)

    try:
        job_id = int(sys.argv[1])
    except ValueError:
        print(f"ERROR: job_id must be an integer, got '{sys.argv[1]}'")
        sys.exit(1)

    new_stage = sys.argv[2]

    conn = turso_db.connect()
    try:
        result = db.set_job_stage(conn, job_id, new_stage)
    except ValueError as e:
        print(f"ERROR: {e}")
        sys.exit(1)
    finally:
        conn.close()

    print(f"Job {result['id']}: {result['title']} @ {result['company_name']}")
    print(f"  {result['from_stage']} -> {result['to_stage']}")


if __name__ == "__main__":
    main()
