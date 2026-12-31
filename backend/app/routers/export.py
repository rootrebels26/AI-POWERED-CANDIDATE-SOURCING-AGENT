from typing import List

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Candidate, Shortlist, User
from app.schemas import ExportRequest
from app.security import record_audit_log, require_recruiter_or_admin
from app.services.exporter import export_candidates_to_csv, export_candidates_to_excel
from app.services.google_sheets import export_to_google_sheets

router = APIRouter(tags=["Export"])


def _select_candidates(db: Session, payload: ExportRequest) -> List[Candidate]:
    query = db.query(Candidate).filter(Candidate.is_archived == False)
    if payload.candidate_ids:
        query = query.filter(Candidate.id.in_(payload.candidate_ids))
    if payload.category:
        query = query.filter(Candidate.primary_category == payload.category)
    if payload.min_score is not None:
        query = query.filter(Candidate.match_score >= payload.min_score)
    if payload.shortlisted_only:
        shortlisted_ids = [s.candidate_id for s in db.query(Shortlist.candidate_id).all()]
        query = query.filter(Candidate.id.in_(shortlisted_ids or [-1]))
    return query.order_by(Candidate.match_score.desc(), Candidate.id.asc()).all()


@router.post("/api/export/excel")
def export_excel(
    payload: ExportRequest,
    request: Request,
    current_user: User = Depends(require_recruiter_or_admin),
    db: Session = Depends(get_db),
):
    candidates = _select_candidates(db, payload)
    xlsx_bytes = export_candidates_to_excel(db, candidates)
    record_audit_log(db, "export_excel", "candidate", user_id=current_user.id, details={"count": len(candidates)}, request=request)
    return Response(
        content=xlsx_bytes,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="nitya_cloudtech_candidates.xlsx"'},
    )


@router.post("/api/export/csv")
def export_csv(
    payload: ExportRequest,
    request: Request,
    current_user: User = Depends(require_recruiter_or_admin),
    db: Session = Depends(get_db),
):
    candidates = _select_candidates(db, payload)
    csv_bytes = export_candidates_to_csv(candidates)
    record_audit_log(db, "export_csv", "candidate", user_id=current_user.id, details={"count": len(candidates)}, request=request)
    return Response(
        content=csv_bytes,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="nitya_cloudtech_candidates.csv"'},
    )


@router.post("/api/export/google-sheets")
def export_google_sheets_endpoint(
    payload: ExportRequest,
    request: Request,
    current_user: User = Depends(require_recruiter_or_admin),
    db: Session = Depends(get_db),
):
    candidates = _select_candidates(db, payload)
    try:
        result = export_to_google_sheets(db, candidates, spreadsheet_id=payload.spreadsheet_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Google Sheets API error: {str(exc)}")

    record_audit_log(
        db,
        "export_google_sheets",
        "candidate",
        user_id=current_user.id,
        details={"count": len(candidates), "spreadsheet_id": result.get("spreadsheet_id")},
        request=request,
    )
    return result
