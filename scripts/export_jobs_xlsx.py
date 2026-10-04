"""
One-off: export one profile's data/raw_jobs/<profile>/jobs_master.json to an .xlsx for manual inspection.
Sheets: Jobs (flattened records), Summary (field completeness + distributions).
Not part of the scout package — ad hoc analysis helper.

Usage:
    python scripts/export_jobs_xlsx.py --profile SG
"""
import argparse
import json
import sys
from collections import Counter
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from config import add_profile_argument  # noqa: E402
from paths import raw_jobs_dir  # noqa: E402

DATA_DIR = Path(__file__).parent.parent / "data"

FIELDS = [
    "source", "external_id", "title", "company_name", "company_domain",
    "url", "location", "remote", "salary_min", "salary_max", "salary_currency",
    "posting_language", "date_posted", "date_found", "tags",
    "apply_url", "contact_email", "contact_name", "contact_phone",
]

HEADER_FILL = PatternFill(start_color="1F2A44", end_color="1F2A44", fill_type="solid")
HEADER_FONT = Font(color="FFFFFF", bold=True)


def style_header(ws, ncols):
    for col in range(1, ncols + 1):
        cell = ws.cell(row=1, column=col)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
    ws.freeze_panes = "A2"


def autosize(ws, ncols, cap=60):
    for col in range(1, ncols + 1):
        letter = get_column_letter(col)
        max_len = max(
            (len(str(ws.cell(row=r, column=col).value or "")) for r in range(1, ws.max_row + 1)),
            default=10,
        )
        ws.column_dimensions[letter].width = min(max(max_len + 2, 10), cap)


def main():
    parser = argparse.ArgumentParser(description="Export a profile's master file to Excel.")
    add_profile_argument(parser, "Profile to export")
    args = parser.parse_args()
    MASTER_FILE = raw_jobs_dir(args.profile) / "jobs_master.json"
    OUT_FILE = DATA_DIR / "analysis" / f"jobs_master_overview_{args.profile}.xlsx"
    records = json.loads(MASTER_FILE.read_text(encoding="utf-8"))
    OUT_FILE.parent.mkdir(parents=True, exist_ok=True)

    wb = Workbook()

    # --- Jobs sheet ---
    ws = wb.active
    ws.title = "Jobs"
    ws.append(FIELDS)
    for rec in records:
        row = []
        for f in FIELDS:
            v = rec.get(f)
            if isinstance(v, list):
                v = ", ".join(str(x) for x in v)
            row.append(v)
        ws.append(row)
    style_header(ws, len(FIELDS))
    autosize(ws, len(FIELDS))
    ws.auto_filter.ref = f"A1:{get_column_letter(len(FIELDS))}{ws.max_row}"

    # --- Summary sheet ---
    sw = wb.create_sheet("Summary")
    total = len(records)

    def non_null(field):
        return sum(1 for r in records if r.get(field) not in (None, "", [], {}))

    sw.append(["Overview"])
    sw["A1"].font = Font(bold=True, size=14)
    sw.append(["Total jobs", total])
    sw.append([])

    sw.append(["Field completeness", "Non-null count", "Coverage %"])
    for f in FIELDS:
        c = non_null(f)
        sw.append([f, c, round(100 * c / total, 1) if total else 0])
    header_row = 5
    for col in range(1, 4):
        cell = sw.cell(row=header_row, column=col)
        cell.font = Font(bold=True)

    start = sw.max_row + 2
    sw.cell(row=start, column=1, value="Jobs by source").font = Font(bold=True)
    sw.cell(row=start + 1, column=1, value="Source")
    sw.cell(row=start + 1, column=2, value="Count")
    for i, (src, cnt) in enumerate(Counter(r.get("source") for r in records).most_common()):
        sw.cell(row=start + 2 + i, column=1, value=src)
        sw.cell(row=start + 2 + i, column=2, value=cnt)

    next_start = start + 2 + len(Counter(r.get("source") for r in records)) + 2
    sw.cell(row=next_start, column=1, value="Remote vs on-site").font = Font(bold=True)
    remote_counts = Counter(r.get("remote") for r in records)
    sw.cell(row=next_start + 1, column=1, value="Remote")
    sw.cell(row=next_start + 1, column=2, value=remote_counts.get(True, 0))
    sw.cell(row=next_start + 2, column=1, value="On-site / not remote")
    sw.cell(row=next_start + 2, column=2, value=remote_counts.get(False, 0))

    next_start2 = next_start + 4
    sw.cell(row=next_start2, column=1, value="Posting language").font = Font(bold=True)
    for i, (lang, cnt) in enumerate(Counter(r.get("posting_language") for r in records).most_common()):
        sw.cell(row=next_start2 + 1 + i, column=1, value=lang)
        sw.cell(row=next_start2 + 1 + i, column=2, value=cnt)

    next_start3 = next_start2 + 1 + len(Counter(r.get("posting_language") for r in records)) + 2
    sw.cell(row=next_start3, column=1, value="Salary currency (where present)").font = Font(bold=True)
    for i, (cur, cnt) in enumerate(Counter(r.get("salary_currency") for r in records if r.get("salary_currency")).most_common()):
        sw.cell(row=next_start3 + 1 + i, column=1, value=cur)
        sw.cell(row=next_start3 + 1 + i, column=2, value=cnt)

    autosize(sw, 3)

    wb.save(OUT_FILE)
    print(f"Written: {OUT_FILE}")
    print(f"Jobs rows: {total}, columns: {len(FIELDS)}")


if __name__ == "__main__":
    main()
