from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Candidate, JobRequirement, Shortlist, User
from app.schemas import ShortlistCreate, ShortlistUpdate
from app.security import get_current_user, record_audit_log, require_recruiter_or_admin

router = APIRouter(tags=["Shortlist"])


@router.get("/api/shortlist")
def list_shortlist(
    job_id: Optional[int] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(Shortlist)
    if job_id is not None:
        query = query.filter(Shortlist.job_id == job_id)
    if status_filter:
        query = query.filter(Shortlist.status == status_filter)

    entries = query.order_by(Shortlist.match_score.desc(), Shortlist.created_at.desc()).all()
    results = []
    for e in entries:
        if not e.candidate or e.candidate.is_archived:
            continue
        results.append({
            "id": e.id,
            "candidate_id": e.candidate_id,
            "job_id": e.job_id,
            "job_title": e.job.job_title if e.job else "General Pool",
            "status": e.status,
            "notes": e.notes,
            "match_score": e.match_score or e.candidate.match_score,
            "history": e.history or [],
            "created_at": e.created_at,
            "updated_at": e.updated_at,
            "candidate": {
                "id": e.candidate.id,
                "full_name": e.candidate.full_name,
                "email": e.candidate.email,
                "current_job_title": e.candidate.current_job_title,
                "current_company": e.candidate.current_company,
                "experience_years": e.candidate.experience_years,
                "current_location": e.candidate.current_location,
                "primary_category": e.candidate.primary_category,
                "skills": e.candidate.skills or [],
                "verification_status": e.candidate.verification_status,
            },
        })
    return results


@router.post("/api/shortlist/{candidate_id}", status_code=status.HTTP_201_CREATED)
def add_to_shortlist(
    candidate_id: int,
    payload: ShortlistCreate,
    request: Request,
    current_user: User = Depends(require_recruiter_or_admin),
    db: Session = Depends(get_db),
):
    cand = db.query(Candidate).filter(Candidate.id == candidate_id, Candidate.is_archived == False).first()
    if not cand:
        raise HTTPException(status_code=404, detail="Candidate not found")

    if payload.job_id:
        job = db.query(JobRequirement).filter(JobRequirement.id == payload.job_id).first()
        if not job:
            raise HTTPException(status_code=404, detail="Job requirement not found")

    existing = (
        db.query(Shortlist)
        .filter(Shortlist.candidate_id == candidate_id, Shortlist.job_id == payload.job_id)
        .first()
    )
    if existing:
        existing.status = payload.status
        if payload.notes is not None:
            existing.notes = payload.notes
        hist = list(existing.history or [])
        hist.append({
            "status": payload.status,
            "notes": payload.notes,
            "by": current_user.full_name,
            "at": datetime.now(timezone.utc).isoformat(),
        })
        existing.history = hist
        db.commit()
        db.refresh(existing)
        return {"id": existing.id, "candidate_id": candidate_id, "status": existing.status, "updated": True}

    entry = Shortlist(
        candidate_id=candidate_id,
        job_id=payload.job_id,
        status=payload.status,
        notes=payload.notes,
        match_score=cand.match_score,
        added_by_id=current_user.id,
        history=[{
            "status": payload.status,
            "notes": payload.notes,
            "by": current_user.full_name,
            "at": datetime.now(timezone.utc).isoformat(),
        }],
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    record_audit_log(db, "shortlist_added", "shortlist", entry.id, user_id=current_user.id, request=request)
    return {"id": entry.id, "candidate_id": candidate_id, "status": entry.status, "created": True}


@router.put("/api/shortlist/{candidate_id}")
def update_shortlist_entry(
    candidate_id: int,
    payload: ShortlistUpdate,
    job_id: Optional[int] = Query(default=None),
    current_user: User = Depends(require_recruiter_or_admin),
    db: Session = Depends(get_db),
):
    q = db.query(Shortlist).filter(Shortlist.candidate_id == candidate_id)
    if job_id is not None:
        q = q.filter(Shortlist.job_id == job_id)
    entry = q.first()
    if not entry:
        raise HTTPException(status_code=404, detail="Shortlist entry not found")

    if payload.status is not None:
        entry.status = payload.status
    if payload.notes is not None:
        entry.notes = payload.notes

    hist = list(entry.history or [])
    hist.append({
        "status": entry.status,
        "notes": entry.notes,
        "by": current_user.full_name,
        "at": datetime.now(timezone.utc).isoformat(),
    })
    entry.history = hist
    db.commit()
    db.refresh(entry)
    return {"id": entry.id, "candidate_id": candidate_id, "status": entry.status, "notes": entry.notes}


@router.delete("/api/shortlist/{candidate_id}")
def remove_from_shortlist(
    candidate_id: int,
    job_id: Optional[int] = Query(default=None),
    request: Request = None,
    current_user: User = Depends(require_recruiter_or_admin),
    db: Session = Depends(get_db),
):
    q = db.query(Shortlist).filter(Shortlist.candidate_id == candidate_id)
    if job_id is not None:
        q = q.filter(Shortlist.job_id == job_id)
    entries = q.all()
    if not entries:
        raise HTTPException(status_code=404, detail="Shortlist entry not found")
    for e in entries:
        db.delete(e)
    db.commit()
    record_audit_log(db, "shortlist_removed", "shortlist", candidate_id, user_id=current_user.id, request=request)
    return {"deleted": True, "candidate_id": candidate_id}
