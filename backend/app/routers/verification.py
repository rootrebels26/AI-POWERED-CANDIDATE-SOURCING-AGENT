from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Candidate, CandidateVerification, User
from app.schemas import EmailVerifyRequest
from app.security import get_current_user, require_recruiter_or_admin
from app.services.verification import verify_email_address

router = APIRouter(tags=["Verification"])


@router.post("/api/verification/email")
def verify_email_endpoint(
    payload: EmailVerifyRequest,
    current_user: User = Depends(require_recruiter_or_admin),
    db: Session = Depends(get_db),
):
    return verify_email_address(
        email=payload.email,
        db=db,
        candidate_id=payload.candidate_id,
        source_attribution="Manual Verification Check",
    )


@router.get("/api/verification/{candidate_id}")
def get_candidate_verification(
    candidate_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cand = db.query(Candidate).filter(Candidate.id == candidate_id).first()
    if not cand:
        raise HTTPException(status_code=404, detail="Candidate not found")

    history = (
        db.query(CandidateVerification)
        .filter(CandidateVerification.candidate_id == candidate_id)
        .order_by(CandidateVerification.verified_at.desc())
        .all()
    )
    return {
        "candidate_id": cand.id,
        "email": cand.email,
        "current_status": cand.verification_status,
        "history": history,
    }
