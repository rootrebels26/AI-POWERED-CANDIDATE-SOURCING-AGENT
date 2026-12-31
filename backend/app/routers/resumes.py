from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Candidate, CandidateResume, CandidateSkill, User
from app.security import get_current_user, record_audit_log, require_recruiter_or_admin
from app.services.ai_engine import classify_candidate_local
from app.services.catalog import normalize_skills_list
from app.services.discovery import create_candidate_record
from app.services.resume_parser import save_private_resume

router = APIRouter(tags=["Resumes"])


@router.post("/api/resumes/upload")
async def upload_resume(
    request: Request,
    file: UploadFile = File(...),
    candidate_id: Optional[int] = Form(default=None),
    current_user: User = Depends(require_recruiter_or_admin),
    db: Session = Depends(get_db),
):
    content = await file.read()
    try:
        parsed = save_private_resume(content, file.filename or "resume.pdf")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    extracted = parsed["extracted_data"]
    cand = None
    if candidate_id:
        cand = db.query(Candidate).filter(Candidate.id == candidate_id).first()
        if not cand:
            raise HTTPException(status_code=404, detail="Candidate not found")
    else:
        # Create a new candidate record from extracted resume data
        cand = create_candidate_record(
            db,
            {
                "full_name": extracted.get("name") or Path(file.filename or "Candidate").stem,
                "email": extracted.get("email"),
                "phone": extracted.get("phone"),
                "linkedin_url": extracted.get("linkedin_url"),
                "professional_profile_url": extracted.get("linkedin_url"),
                "skills": extracted.get("skills") or [],
                "experience_years": extracted.get("experience_years") or 0.0,
                "education_summary": "; ".join(extracted.get("education") or []),
                "resume_text": parsed["extracted_text"],
                "source_name": "Resume Upload",
                "source_reference": file.filename,
            },
        )

    cand.resume_file_path = parsed["stored_path"]
    cand.resume_text = parsed["extracted_text"]
    merged_skills = normalize_skills_list((cand.skills or []) + (extracted.get("skills") or []))
    cand.skills = merged_skills

    existing_norm = {s.normalized_name for s in cand.skill_records}
    for sk in merged_skills:
        if sk.lower() not in existing_norm:
            db.add(CandidateSkill(candidate_id=cand.id, skill_name=sk, normalized_name=sk.lower(), source="resume"))

    cls_res = classify_candidate_local(
        job_title=cand.current_job_title or "",
        skills=merged_skills,
        resume_text=parsed["extracted_text"],
        db=db,
    )
    if not cand.primary_category or cand.primary_category == "Other Technical":
        cand.primary_category = cls_res["primary_category"]
        cand.secondary_categories = cls_res["secondary_categories"]

    resume_rec = CandidateResume(
        candidate_id=cand.id,
        original_filename=file.filename or "resume",
        stored_path=parsed["stored_path"],
        file_type=parsed["file_type"],
        file_size_bytes=parsed["file_size_bytes"],
        extracted_text=parsed["extracted_text"],
        extracted_data=extracted,
        is_reviewed=False,
    )
    db.add(resume_rec)
    db.commit()
    db.refresh(resume_rec)

    record_audit_log(db, "resume_uploaded", "resume", resume_rec.id, user_id=current_user.id, request=request)
    return {
        "resume_id": resume_rec.id,
        "candidate_id": cand.id,
        "original_filename": resume_rec.original_filename,
        "file_type": resume_rec.file_type,
        "file_size_bytes": resume_rec.file_size_bytes,
        "extracted_data": extracted,
        "extracted_text_preview": parsed["extracted_text"][:1000],
    }


@router.get("/api/resumes/{candidate_id}")
def get_candidate_resumes(
    candidate_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    resumes = (
        db.query(CandidateResume)
        .filter(CandidateResume.candidate_id == candidate_id)
        .order_by(CandidateResume.uploaded_at.desc())
        .all()
    )
    return [
        {
            "id": r.id,
            "candidate_id": r.candidate_id,
            "original_filename": r.original_filename,
            "file_type": r.file_type,
            "file_size_bytes": r.file_size_bytes,
            "extracted_data": r.extracted_data,
            "extracted_text": r.extracted_text,
            "is_reviewed": r.is_reviewed,
            "uploaded_at": r.uploaded_at,
        }
        for r in resumes
    ]


@router.get("/api/resumes/{candidate_id}/download")
def download_private_resume(
    candidate_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rec = (
        db.query(CandidateResume)
        .filter(CandidateResume.candidate_id == candidate_id)
        .order_by(CandidateResume.uploaded_at.desc())
        .first()
    )
    if not rec or not Path(rec.stored_path).exists():
        raise HTTPException(status_code=404, detail="Resume file not found")
    return FileResponse(path=rec.stored_path, filename=rec.original_filename)


@router.delete("/api/resumes/{candidate_id}")
def delete_candidate_resumes(
    candidate_id: int,
    request: Request,
    current_user: User = Depends(require_recruiter_or_admin),
    db: Session = Depends(get_db),
):
    resumes = db.query(CandidateResume).filter(CandidateResume.candidate_id == candidate_id).all()
    if not resumes:
        raise HTTPException(status_code=404, detail="No resumes found for candidate")

    for r in resumes:
        p = Path(r.stored_path)
        if p.exists():
            try:
                p.unlink()
            except OSError:
                pass
        db.delete(r)

    cand = db.query(Candidate).filter(Candidate.id == candidate_id).first()
    if cand:
        cand.resume_file_path = None
        cand.resume_text = None

    db.commit()
    record_audit_log(db, "resume_deleted", "candidate", candidate_id, user_id=current_user.id, request=request)
    return {"deleted": True, "candidate_id": candidate_id}
