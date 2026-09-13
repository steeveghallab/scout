"""scout search orchestrator — loads all passive source plugins and runs them."""

import importlib
import json
import pkgutil
import sys
from datetime import date
from pathlib import Path

# Windows console may not support all Unicode — replace unmappable chars
if sys.stdout.encoding and sys.stdout.encoding.lower() not in ("utf-8", "utf-16"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import discovery.sources.passive as _passive_pkg
from discovery.base import BaseSource

_PROJECT_ROOT = Path(__file__).parent.parent
_OUTPUT_DIR = _PROJECT_ROOT / "data" / "raw_jobs"


def _load_passive_sources(config: dict, source_filter: str | None, include_experimental: bool) -> list:
    sources = []
    for _, name, _ in pkgutil.iter_modules(_passive_pkg.__path__):
        mod = importlib.import_module(f"discovery.sources.passive.{name}")
        src_name = getattr(mod, "SOURCE_NAME", name)
        tier = getattr(mod, "SOURCE_TIER", "best_effort")

        if source_filter and src_name != source_filter:
            continue
        if not source_filter and tier == "experimental" and not include_experimental:
            continue

        needs_browser = getattr(mod, "NEEDS_BROWSER", False)
        if needs_browser:
            try:
                import playwright  # noqa: F401
            except ImportError:
                print(f"  SKIPPED [{src_name}]: needs Playwright (pip install scout[browser])")
                continue

        cls = next(
            (v for v in vars(mod).values()
             if isinstance(v, type) and issubclass(v, BaseSource) and v is not BaseSource),
            None,
        )
        if cls:
            sources.append((src_name, tier, cls))
    return sources


def _append_to_output(output_path: Path, records: list[dict]) -> None:
    existing = []
    if output_path.exists():
        with output_path.open(encoding="utf-8") as f:
            existing = json.load(f)
    existing.extend(records)
    with output_path.open("w", encoding="utf-8") as f:
        json.dump(existing, f, ensure_ascii=False, indent=2, default=str)


def run_search(
    config: dict,
    profile: dict,
    source_filter: str | None = None,
    test: bool = False,
    refresh: bool = False,
    include_experimental: bool = False,
) -> None:
    sources = _load_passive_sources(config, source_filter, include_experimental)

    if not sources:
        print(f"No sources matched (filter: {source_filter or 'none'})")
        return

    _OUTPUT_DIR.mkdir(exist_ok=True)
    output_path = _OUTPUT_DIR / f"jobs_{date.today().isoformat()}.json"

    total_new = 0

    for src_name, tier, cls in sources:
        instance = cls(config)

        if refresh:
            cache_path = instance._cache_path()
            if cache_path.exists():
                cache_path.unlink()

        try:
            records = instance.run(profile)
        except Exception as exc:
            print(f"  FAIL [{src_name}]: {exc}")
            continue

        if not records:
            print(f"  SUSPECT: 0 records [{src_name}]")
            continue

        _append_to_output(output_path, records)
        total_new += len(records)

        if test:
            sample = records[:3]
            print(f"\n{'-'*50}")
            print(f"  SOURCE: {src_name}  ({len(records)} results — saved)")
            for r in sample:
                print(f"  title    : {r.get('title')}")
                print(f"  company  : {r.get('company_name')}")
                print(f"  location : {r.get('location')}  remote={r.get('remote')}")
                print(f"  url      : {r.get('url')}")
                print()
        else:
            print(f"  OK: {len(records)} [{src_name}]")

    if not test:
        print(f"\n{total_new} jobs written to {output_path}")
