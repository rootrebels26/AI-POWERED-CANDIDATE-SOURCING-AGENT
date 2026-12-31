import csv
import io
from typing import Dict, List

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from sqlalchemy.orm import Session

from app.models import Candidate, Shortlist

EXPORT_HEADERS = [
    "Candidate ID",
    "Full Name",
    "Job Title",
    "Email",
    "Phone",
    "Technical Skills",
    "Experience",
    "Current Company",
    "Current Location",
    "Preferred Location",
    "LinkedIn URL",
    "Profile URL",
    "Match Score",
    "Verification Status",
    "Source Name",
    "Source URL",
    "Date Added",
]

WORKSHEET_NAMES = [
    "DATA ANALYSTS",
    "DATA ENGINEERS",
    "POWER BI DEVELOPERS",
    "SQL DEVELOPERS",
    "AZURE DATA ENGINEERS",
    "PYSPARK DEVELOPERS",
    "SHORTLISTED CANDIDATES",
]


def candidate_to_row(c: Candidate) -> List:
    return [
        c.id,
        c.full_name,
        c.current_job_title or "",
        c.email or "",
        c.phone or "",
        ", ".join(c.skills or []),
        round(float(c.experience_years or 0.0), 1),
        c.current_company or "",
        c.current_location or "",
        c.preferred_location or "",
        c.linkedin_url or "",
        c.professional_profile_url or "",
        round(float(c.match_score or 0.0), 1),
        c.verification_status or "Unverified",
        c.source_name or "",
        c.source_url or "",
        c.created_at.strftime("%Y-%m-%d") if c.created_at else "",
    ]


def _bucket_candidates(candidates: List[Candidate], shortlisted_ids: set) -> Dict[str, List[Candidate]]:
    buckets: Dict[str, List[Candidate]] = {name: [] for name in WORKSHEET_NAMES}
    for c in candidates:
        title_l = (c.current_job_title or "").lower()
        skills_l = {s.lower() for s in (c.skills or [])}
        cat = c.primary_category or ""

        if cat == "Data Analyst" or "data analyst" in title_l or "business analyst" in title_l or "bi analyst" in title_l:
            buckets["DATA ANALYSTS"].append(c)
        if cat == "Data Engineer" or "data engineer" in title_l or "etl" in title_l:
            buckets["DATA ENGINEERS"].append(c)
        if "power bi" in title_l or "power bi" in skills_l:
            buckets["POWER BI DEVELOPERS"].append(c)
        if "sql developer" in title_l or "sql" in skills_l:
            buckets["SQL DEVELOPERS"].append(c)
        if "azure" in title_l or "azure data factory" in skills_l or "azure databricks" in skills_l:
            buckets["AZURE DATA ENGINEERS"].append(c)
        if "pyspark" in title_l or "pyspark" in skills_l or "apache spark" in skills_l:
            buckets["PYSPARK DEVELOPERS"].append(c)
        if c.id in shortlisted_ids:
            buckets["SHORTLISTED CANDIDATES"].append(c)

    return buckets


def export_candidates_to_excel(db: Session, candidates: List[Candidate]) -> bytes:
    shortlisted_ids = {s.candidate_id for s in db.query(Shortlist.candidate_id).all()}
    buckets = _bucket_candidates(candidates, shortlisted_ids)

    wb = Workbook()
    # Remove default sheet
    wb.remove(wb.active)

    header_fill = PatternFill(start_color="1E40AF", end_color="1E40AF", fill_type="solid")
    header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    thin_border = Border(
        left=Side(style="thin", color="D1D5DB"),
        right=Side(style="thin", color="D1D5DB"),
        top=Side(style="thin", color="D1D5DB"),
        bottom=Side(style="thin", color="D1D5DB"),
    )

    col_widths = [13, 24, 24, 28, 16, 40, 12, 22, 18, 18, 32, 32, 13, 18, 18, 30, 14]

    for sheet_name in WORKSHEET_NAMES:
        ws = wb.create_sheet(title=sheet_name)
        ws.append(EXPORT_HEADERS)
        ws.freeze_panes = "A2"

        for col_idx in range(1, len(EXPORT_HEADERS) + 1):
            cell = ws.cell(row=1, column=col_idx)
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal="center", vertical="center")
            cell.border = thin_border
            ws.column_dimensions[get_column_letter(col_idx)].width = col_widths[col_idx - 1]

        ws.row_dimensions[1].height = 24

        rows = buckets[sheet_name]
        for row_idx, cand in enumerate(rows, start=2):
            row_vals = candidate_to_row(cand)
            ws.append(row_vals)
            for col_idx in range(1, len(EXPORT_HEADERS) + 1):
                c = ws.cell(row=row_idx, column=col_idx)
                c.border = thin_border
                c.alignment = Alignment(vertical="center", wrap_text=(col_idx == 6))

        last_row = max(1, len(rows) + 1)
        ws.auto_filter.ref = f"A1:{get_column_letter(len(EXPORT_HEADERS))}{last_row}"

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf.getvalue()


def export_candidates_to_csv(candidates: List[Candidate]) -> bytes:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(EXPORT_HEADERS)
    for c in candidates:
        writer.writerow(candidate_to_row(c))
    return buf.getvalue().encode("utf-8-sig")
