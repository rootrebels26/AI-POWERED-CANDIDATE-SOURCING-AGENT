from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import (
    Candidate,
    ContactPermission,
    OutreachApproval,
    OutreachLog,
    SuppressionList,
    User,
)
from app.schemas import OutreachDraftCreate, OutreachReviewIn
from app.security import get_current_user, record_audit_log, require_admin, require_recruiter_or_admin

router = APIRouter(tags=["Outreach"])


@router.get("/api/outreach")
def list_outreach(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    approvals = db.query(OutreachApproval).order_by(OutreachApproval.created_at.desc()).all()
    logs = db.query(OutreachLog).order_by(OutreachLog.created_at.desc()).limit(100).all()
    return {
        "approvals": [
            {
                "id": a.id,
                "candidate_id": a.candidate_id,
                "candidate_name": a.candidate.full_name if a.candidate else "Unknown",
                "candidate_email": a.candidate.email if a.candidate else None,
                "job_id": a.job_id,
                "channel": a.channel,
                "subject": a.subject,
                "draft_message": a.draft_message,
                "status": a.status,
                "review_notes": a.review_notes,
                "created_at": a.created_at,
                "reviewed_at": a.reviewed_at,
            }
            for a in approvals
        ],
        "logs": logs,
    }


@router.post("/api/outreach/draft", status_code=status.HTTP_201_CREATED)
def create_outreach_draft(
    payload: OutreachDraftCreate,
    request: Request,
    current_user: User = Depends(require_recruiter_or_admin),
    db: Session = Depends(get_db),
):
    cand = db.query(Candidate).filter(Candidate.id == payload.candidate_id, Candidate.is_archived == False).first()
    if not cand:
        raise HTTPException(status_code=404, detail="Candidate not found")

    # Check suppression list
    if cand.email:
        suppressed = db.query(SuppressionList).filter(SuppressionList.email == cand.email.lower()).first()
        if suppressed:
            raise HTTPException(status_code=403, detail=f"Candidate is on the suppression list ({suppressed.reason}).")

    # Check contact permission or consent
    perm = (
        db.query(ContactPermission)
        .filter(
            ContactPermission.candidate_id == cand.id,
            ContactPermission.channel == payload.channel,
            ContactPermission.is_granted == True,
        )
        .first()
    )
    if not perm and cand.consent_status not in ("Granted", "Approved"):
        raise HTTPException(
            status_code=403,
            detail="No valid contact permission or consent recorded for this candidate/channel.",
        )

    approval = OutreachApproval(
        candidate_id=cand.id,
        job_id=payload.job_id,
        channel=payload.channel,
        subject=payload.subject,
        draft_message=payload.draft_message,
        status="Pending Approval",
        requested_by_id=current_user.id,
    )
    db.add(approval)
    cand.outreach_status = "Pending Approval"
    db.flush()

    db.add(OutreachLog(
        candidate_id=cand.id,
        approval_id=approval.id,
        channel=payload.channel,
        action="draft_created",
        status="Pending Approval",
        actor_id=current_user.id,
        details=f"Draft '{payload.subject}' submitted for admin approval.",
    ))
    db.commit()
    db.refresh(approval)
    record_audit_log(db, "outreach_draft_created", "outreach", approval.id, user_id=current_user.id, request=request)
    return {"id": approval.id, "status": approval.status}


@router.post("/api/outreach/{approval_id}/approve")
def approve_outreach(
    approval_id: int,
    payload: OutreachReviewIn,
    request: Request,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    approval = db.query(OutreachApproval).filter(OutreachApproval.id == approval_id).first()
    if not approval:
        raise HTTPException(status_code=404, detail="Outreach approval request not found")

    approval.status = "Approved"
    approval.reviewed_by_id = current_user.id
    approval.review_notes = payload.review_notes
    approval.reviewed_at = datetime.now(timezone.utc)

    cand = db.query(Candidate).filter(Candidate.id == approval.candidate_id).first()
    if cand:
        cand.outreach_status = "Approved"

    db.add(OutreachLog(
        candidate_id=approval.candidate_id,
        approval_id=approval.id,
        channel=approval.channel,
        action="outreach_approved",
        status="Approved",
        actor_id=current_user.id,
        details=payload.review_notes or "Approved by administrator.",
    ))
    db.commit()
    record_audit_log(db, "outreach_approved", "outreach", approval.id, user_id=current_user.id, request=request)
    return {"id": approval.id, "status": "Approved"}


@router.post("/api/outreach/{approval_id}/reject")
def reject_outreach(
    approval_id: int,
    payload: OutreachReviewIn,
    request: Request,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    approval = db.query(OutreachApproval).filter(OutreachApproval.id == approval_id).first()
    if not approval:
        raise HTTPException(status_code=404, detail="Outreach approval request not found")

    approval.status = "Rejected"
    approval.reviewed_by_id = current_user.id
    approval.review_notes = payload.review_notes
    approval.reviewed_at = datetime.now(timezone.utc)

    cand = db.query(Candidate).filter(Candidate.id == approval.candidate_id).first()
    if cand:
        cand.outreach_status = "Not Contacted"

    db.add(OutreachLog(
        candidate_id=approval.candidate_id,
        approval_id=approval.id,
        channel=approval.channel,
        action="outreach_rejected",
        status="Rejected",
        actor_id=current_user.id,
        details=payload.review_notes or "Rejected by administrator.",
    ))
    db.commit()
    record_audit_log(db, "outreach_rejected", "outreach", approval.id, user_id=current_user.id, request=request)
    return {"id": approval.id, "status": "Rejected"}
