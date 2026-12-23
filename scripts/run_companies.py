"""
scripts/run_companies.py — active-track company collection.

Runs every active-track source plugin (src/discovery/sources/active/*.py) and
upserts results into data/raw_companies/<profile>/companies_master.json, deduped by
domain (when known) else normalized company name.

Unlike scripts/run_jobs.py, there's no daily-file + consolidate step: active
sources are slow-changing directories (saved lists reused for days), so writing straight
to one master file on each run is enough — no need to preserve day-by-day
snapshots the way job postings need them.

Usage:
    python scripts/run_companies.py --profile SG [--source <name>] [--refresh]
"""

import argparse
import importlib
import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from discovery.base import check_settings  # noqa: E402
from discovery.sources.active._base import norm_domain, norm_name  # noqa: E402
from certificates import use_own_certificates  # noqa: E402
from config import add_profile_argument, load_config  # noqa: E402
from paths import raw_companies_dir  # noqa: E402

PROJECT_ROOT = Path(__file__).parent.parent
ACTIVE_DIR = PROJECT_ROOT / "src" / "discovery" / "sources" / "active"
CACHE_DIR = PROJECT_ROOT / "cache" / "active"   # the company directories are the same for everyone
DATA_DIR = None       # set in main(): data/raw_companies/<profile>/
MASTER_FILE = None


def load_plugins():
    plugins = []
    for path in sorted(ACTIVE_DIR.glob("*.py")):
        if path.name.startswith("_"):
            continue
        mod_name = f"discovery.sources.active.{path.stem}"
        try:
            mod = importlib.import_module(mod_name)
        except Exception as e:
            print(f"  WARNING: could not import {path.stem}: {e}")
            continue
        if not hasattr(mod, "fetch"):
            continue
        plugins.append(mod)
    return plugins


def dedup_key(record: dict) -> str:
    domain = record.get("domain")
    if domain:
        return f"domain:{norm_domain(domain) or domain}"
    return f"name:{norm_name(record.get('name', ''))}"


def load_master() -> dict:
    if not MASTER_FILE.exists():
        return {}
    try:
        records = json.loads(MASTER_FILE.read_text(encoding="utf-8"))
    except Exception as e:
        print(f"  WARNING: could not parse existing {MASTER_FILE.name}: {e}")
        return {}
    return {dedup_key(r): r for r in records}


def main() -> None:
    global DATA_DIR, MASTER_FILE
    parser = argparse.ArgumentParser(description="Run active-track company sources.")
    add_profile_argument(parser, "Profile whose company list is updated")
    parser.add_argument("--source", metavar="NAME", help="Run only this one source")
    parser.add_argument("--refresh", action="store_true", help="Bypass cache — force re-fetch")
    args = parser.parse_args()
    use_own_certificates()

    DATA_DIR = raw_companies_dir(args.profile)
    MASTER_FILE = DATA_DIR / "companies_master.json"
    print(f"Profile: {args.profile}   companies file: {MASTER_FILE}")

    config = {**load_config(), "cache_active_dir": str(CACHE_DIR)}
    try:
        check_settings(config)
    except ValueError as e:
        print(f"ERROR: {e}")
        sys.exit(1)

    if args.refresh:
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        for f in CACHE_DIR.glob("*.json"):
            f.unlink()

    plugins = load_plugins()
    master = load_master()
    starting_count = len(master)

    sources_run = 0
    sources_failed = 0
    new_count = 0
    updated_count = 0

    for mod in plugins:
        source_name = getattr(mod, "SOURCE_NAME", mod.__name__)
        if args.source and source_name != args.source:
            continue
        needs_browser = getattr(mod, "NEEDS_BROWSER", False)
        if needs_browser:
            try:
                import playwright  # noqa: F401
            except ImportError:
                print(f"  SKIPPED [{source_name}]: needs Playwright (pip install scout[browser])")
                continue

        try:
            records = mod.fetch(config)
            sources_run += 1
        except Exception as e:
            print(f"  ERR {source_name}: {e}")
            sources_failed += 1
            continue

        for rec in records:
            rec.setdefault("date_found", date.today().isoformat())
            key = dedup_key(rec)
            if key in master:
                master[key]["sources"] = sorted(set(master[key].get("sources", [master[key].get("source")])) | {rec.get("source")})
                master[key].update({k: v for k, v in rec.items() if v not in (None, [], "")})
                updated_count += 1
            else:
                rec["sources"] = [rec.get("source")]
                master[key] = rec
                new_count += 1

    if args.source and sources_run == 0:
        print(f"No source matched (filter: {args.source})")
        return

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    merged = sorted(master.values(), key=lambda r: r.get("name") or "")
    MASTER_FILE.write_text(
        json.dumps(merged, ensure_ascii=False, indent=2, default=str),
        encoding="utf-8",
    )

    print()
    print("-" * 45)
    print(f"Sources run:      {sources_run:>6}")
    print(f"Sources failed:   {sources_failed:>6}")
    print(f"New companies:    {new_count:>6}")
    print(f"Updated existing: {updated_count:>6}")
    print(f"Total in master:  {len(merged):>6}  (was {starting_count})  ->  {MASTER_FILE}")
    print("-" * 45)


if __name__ == "__main__":
    main()
