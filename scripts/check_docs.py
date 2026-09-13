#!/usr/bin/env python3
"""
scripts/check_docs.py — deterministic documentation consistency checker.

No LLM, no network — pure filesystem/regex checks. Built 2026-09-13 after a full manual
documentation reorg needed 6 rounds of agent-based audits to catch stale counts, dangling
cross-references, and leftover rows for deleted files. Those are all mechanically checkable,
so this script catches them automatically instead of relying on someone remembering to run
a manual audit. It does NOT replace `.claude/commands/check-structure.md` (the deep semantic
audit) — this is the fast, cheap, always-on floor; that's the periodic deep dive.

Usage:
    python scripts/check_docs.py            # run all checks, print report
    python scripts/check_docs.py --strict    # exit 1 on any finding (for pre-commit)

Exit code: 0 if clean (or --strict not passed), 1 if --strict and findings exist.
"""

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
PASSIVE_DIR = ROOT / "src" / "discovery" / "sources" / "passive"
ACTIVE_DIR = ROOT / "src" / "discovery" / "sources" / "active"
ROOT_CLAUDE = ROOT / "CLAUDE.md"
DISCOVERY_CLAUDE = ROOT / "src" / "discovery" / "CLAUDE.md"
DEAD_SOURCES = ROOT / "docs" / "dead-sources.md"
FULL_TOOL_SPEC = ROOT / "docs" / "full-tool-spec.md"
PLUGIN_HISTORY_ARCHIVE = ROOT / "docs" / "source-research" / "plugin-history-archive.md"

findings: list[str] = []


def flag(msg: str) -> None:
    findings.append(msg)


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8") if path.exists() else ""


# ── Check 1: passive source count claim in root CLAUDE.md ──────────────────────

def check_passive_count():
    actual = len([p for p in PASSIVE_DIR.glob("*.py") if p.stem != "__init__"])
    text = read(ROOT_CLAUDE)
    m = re.search(r"(\d+)\s+passive source plugins on disk", text)
    if not m:
        flag("root CLAUDE.md: could not find a 'N passive source plugins on disk' claim to check")
        return
    claimed = int(m.group(1))
    if claimed != actual:
        flag(f"root CLAUDE.md claims {claimed} passive source plugins, actual count on disk is {actual}")


# ── Check 2: every §-quoted heading reference resolves exactly ─────────────────

def real_headings(path: Path) -> set[str]:
    text = read(path)
    return {re.sub(r"\s+", " ", h).strip() for h in re.findall(r"^#{1,6}\s+(.+?)\s*$", text, re.MULTILINE)}


def check_cross_references():
    """For each mention of a target doc, look only at the §-refs immediately following
    that specific mention (up to the next '.' or line break that ends the reference),
    not every §-ref anywhere else in the file — a file can legitimately reference
    multiple different docs with their own §-refs in different places."""
    targets = {
        "docs/full-tool-spec.md": real_headings(FULL_TOOL_SPEC),
        "docs/dead-sources.md": real_headings(DEAD_SOURCES),
        "docs/source-research/plugin-history-archive.md": real_headings(PLUGIN_HISTORY_ARCHIVE),
    }
    claude_files = list(ROOT.rglob("CLAUDE.md"))
    for cf in claude_files:
        text = read(cf)
        for target_name, headings in targets.items():
            pattern = re.escape(target_name) + r'\s*(?:§+)((?:\s*"[^"]*"\s*/?)+)'
            for m in re.finditer(pattern, text):
                chunk = m.group(0)
                # Whitespace-normalize before comparing — hard-wrapped markdown lines
                # otherwise put a literal newline inside a quoted heading string.
                for ref in re.findall(r'"([^"]+)"', chunk):
                    norm_ref = re.sub(r"\s+", " ", ref).strip()
                    if norm_ref not in headings:
                        flag(f'{cf.relative_to(ROOT)}: references heading "{norm_ref}" in '
                             f"{target_name}, but no exact-matching heading exists there")


# ── Check 3: retired sources don't reappear as live status rows ────────────────

def check_retired_leakage():
    dead_text = read(DEAD_SOURCES)
    m = re.search(r"## RETIRED.*?\n\n(.*?)\n\n---", dead_text, re.DOTALL)
    if not m:
        return
    retired_names = re.findall(r"\|\s*([\w.]+)\.py\s*\|", m.group(1))
    discovery_text = read(DISCOVERY_CLAUDE)
    for name in retired_names:
        # A markdown table row (`| name.py | ... |`) for a deleted file is a real bug —
        # a leftover live status row. A prose mention (e.g. in "Lessons learned",
        # citing it as a case study) is legitimate and not flagged.
        if re.search(rf"^\|\s*{re.escape(name)}\.py\s*\|", discovery_text, re.MULTILINE):
            flag(f"src/discovery/CLAUDE.md: '{name}.py' (retired, plugin file deleted) still has "
                 f"a live status-table row")
        if (PASSIVE_DIR / f"{name}.py").exists():
            flag(f"docs/dead-sources.md lists '{name}.py' as RETIRED, but the file still exists "
                 f"at src/discovery/sources/passive/{name}.py")


# ── Check 4: every module folder in root CLAUDE.md's index has a CLAUDE.md ─────

def check_module_index():
    text = read(ROOT_CLAUDE)
    m = re.search(r"## Sub-CLAUDE\.md index.*?\n\n(.*?)\n\n---", text, re.DOTALL)
    if not m:
        flag("root CLAUDE.md: could not find the 'Sub-CLAUDE.md index' table to check")
        return
    folders = re.findall(r"\|\s*`([^`]+/)`\s*\|", m.group(1))
    for folder in folders:
        claude_path = ROOT / folder / "CLAUDE.md"
        if not claude_path.exists():
            flag(f"root CLAUDE.md's Sub-CLAUDE.md index lists '{folder}' but "
                 f"{folder}CLAUDE.md doesn't exist")


# ── Check 5: every plugin declares SOURCE_NAME and SOURCE_TIER ─────────────────

def check_plugin_interface():
    for folder in (PASSIVE_DIR, ACTIVE_DIR):
        for path in folder.glob("*.py"):
            if path.stem == "__init__" or path.stem.startswith("_"):
                continue
            text = read(path)
            if "SOURCE_NAME" not in text:
                flag(f"{path.relative_to(ROOT)}: missing SOURCE_NAME")
            if "SOURCE_TIER" not in text:
                flag(f"{path.relative_to(ROOT)}: missing SOURCE_TIER")


# ── Check 6: files referenced as "always update X" actually exist ─────────────

def check_referenced_files_exist():
    checklist = ROOT / "docs" / "update-checklist.md"
    text = read(checklist)
    for m in re.finditer(r"`([\w./~-]+\.md)`", text):
        ref = m.group(1)
        if ref.startswith("~/") or "/" not in ref:
            continue  # memory files (outside the repo) or a bare filename like
            # "MEMORY.md" — ambiguous without a path, likely the memory-system index
        if not (ROOT / ref).exists():
            flag(f"docs/update-checklist.md references '{ref}', which doesn't exist in the repo")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--strict", action="store_true", help="exit 1 if any finding")
    args = parser.parse_args()

    check_passive_count()
    check_cross_references()
    check_retired_leakage()
    check_module_index()
    check_plugin_interface()
    check_referenced_files_exist()

    print(f"=== check_docs.py — {len(findings)} finding(s) ===")
    for f in findings:
        print(f"  - {f}")
    if not findings:
        print("  (clean)")

    if args.strict and findings:
        sys.exit(1)
    sys.exit(0)


if __name__ == "__main__":
    main()
