"""Where each profile's data lives. One folder per profile, so profiles never share a file:

    data/raw_jobs/<profile>/jobs_<date>.json, jobs_master.json, archived/
    data/raw_companies/<profile>/companies_master.json

SCOUT_RAW_JOBS_DIR / SCOUT_RAW_COMPANIES_DIR point every script at other folders (a test copy).
"""

import os
import re
from pathlib import Path

PROJECT_ROOT = Path(__file__).parent.parent
RAW_JOBS_ROOT = Path(os.environ.get("SCOUT_RAW_JOBS_DIR") or PROJECT_ROOT / "data" / "raw_jobs")
RAW_COMPANIES_ROOT = Path(os.environ.get("SCOUT_RAW_COMPANIES_DIR") or PROJECT_ROOT / "data" / "raw_companies")


def profile_slug(name: str) -> str:
    """A profile name made safe for a file name."""
    return re.sub(r"[^A-Za-z0-9_-]+", "_", str(name)).strip("_") or "profile"


def raw_jobs_dir(profile_name: str) -> Path:
    """The folder of one profile's daily files, master file and archive."""
    return RAW_JOBS_ROOT / profile_slug(profile_name)


def raw_companies_dir(profile_name: str) -> Path:
    return RAW_COMPANIES_ROOT / profile_slug(profile_name)
