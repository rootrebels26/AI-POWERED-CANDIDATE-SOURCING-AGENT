from typing import List

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Candidate, CandidateJobMatch, JobRequirement, JobSkillRequirement, User
from app.schemas import JobCreate, JobOut, JobUpdate
from app.security import get_current_user, record_audit_log, require_recruiter_or_admin
from app.services.ai_engine import get_matching_weights, score_candidate_against_job
from app.services.catalog import normalize_skills_list

router = APIRouter(tags=["Jobs"])


def _run_job_matching(db: Session, job: JobRequirement) -> List[dict]:
    weights = get_matching_weights(db)
    candidates = db.query(Candidate).filter(Candidate.is_archived == False).all()
    results = []

    for cand in candidates:
        res = score_candidate_against_job(
            candidate_title=cand.current_job_title or "",
            candidate_skills=cand.skills or [],
            candidate_experience=cand.experience_years,
            candidate_location=cand.current_location or "",
            candidate_preferred_location=cand.preferred_location or "",
            candidate_summary=cand.professional_summary or "",
            candidate_resume_text=cand.resume_text or "",
            job_title=job.job_title,
            required_skills=job.required_skills or [],
            optional_skills=job.optional_skills or [],
            min_experience=job.min_experience,
            max_experience=job.max_experience,
            preferred_cities=job.preferred_cities or [],
            job_description=job.job_description or "",
            weights=weights,
        )
        existing = (
            db.query(CandidateJobMatch)
            .filter(CandidateJobMatch.candidate_id == cand.id, CandidateJobMatch.job_id == job.id)
            .first()
        )
        if existing:
            existing.match_score = res["total_score"]
            existing.match_category = res["match_category"]
            existing.matched_skills = res["matched_skills"]
            existing.missing_skills = res["missing_skills"]
            existing.explanation = res["explanation"]
            existing.breakdown = res["breakdown"]
        else:
            db.add(CandidateJobMatch(
                candidate_id=cand.id,
                job_id=job.id,
                match_score=res["total_score"],
                match_category=res["match_category"],
                matched_skills=res["matched_skills"],
                missing_skills=res["missing_skills"],
                explanation=res["explanation"],
                breakdown=res["breakdown"],
            ))
        if res["total_score"] > cand.match_score:
            cand.match_score = res["total_score"]

        results.append({
            "candidate_id": cand.id,
            "full_name": cand.full_name,
            "current_job_title": cand.current_job_title,
            "current_location": cand.current_location,
            "experience_years": cand.experience_years,
            "skills": cand.skills or [],
            **res,
        })

    db.commit()
    results.sort(key=lambda x: x["total_score"], reverse=True)
    return results


@router.get("/api/jobs", response_model=List[JobOut])
def list_jobs(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return db.query(JobRequirement).order_by(JobRequirement.created_at.desc()).all()


@router.get("/api/jobs/{job_id}")
def get_job_details(job_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    job = db.query(JobRequirement).filter(JobRequirement.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job requirement not found")

    matches = (
        db.query(CandidateJobMatch)
        .filter(CandidateJobMatch.job_id == job_id)
        .order_by(CandidateJobMatch.match_score.desc())
        .all()
    )
    enriched_matches = []
    for m in matches:
        if m.candidate and not m.candidate.is_archived:
            enriched_matches.append({
                "candidate_id": m.candidate_id,
                "full_name": m.candidate.full_name,
                "current_job_title": m.candidate.current_job_title,
                "current_location": m.candidate.current_location,
                "experience_years": m.candidate.experience_years,
                "skills": m.candidate.skills or [],
                "match_score": m.match_score,
                "match_category": m.match_category,
                "matched_skills": m.matched_skills or [],
                "missing_skills": m.missing_skills or [],
                "explanation": m.explanation,
                "breakdown": m.breakdown or {},
            })

    return {"job": JobOut.model_validate(job), "matches": enriched_matches}


@router.post("/api/jobs", response_model=JobOut, status_code=status.HTTP_201_CREATED)
def create_job(
    payload: JobCreate,
    request: Request,
    current_user: User = Depends(require_recruiter_or_admin),
    db: Session = Depends(get_db),
):
    req_skills = normalize_skills_list(payload.required_skills)
    opt_skills = normalize_skills_list(payload.optional_skills)
    job = JobRequirement(
        job_title=payload.job_title.strip(),
        company=payload.company.strip(),
        job_description=payload.job_description,
        required_category=payload.required_category,
        required_skills=req_skills,
        optional_skills=opt_skills,
        min_experience=payload.min_experience,
        max_experience=payload.max_experience,
        preferred_cities=payload.preferred_cities,
        employment_type=payload.employment_type,
        hiring_status=payload.hiring_status,
        created_by_id=current_user.id,
    )
    db.add(job)
    db.flush()

    for sk in req_skills:
        db.add(JobSkillRequirement(job_id=job.id, skill_name=sk, is_required=True))
    for sk in opt_skills:
        db.add(JobSkillRequirement(job_id=job.id, skill_name=sk, is_required=False))

    db.commit()
    db.refresh(job)
    _run_job_matching(db, job)
    record_audit_log(db, "job_created", "job_requirement", job.id, user_id=current_user.id, request=request)
    return JobOut.model_validate(job)


@router.put("/api/jobs/{job_id}", response_model=JobOut)
def update_job(
    job_id: int,
    payload: JobUpdate,
    request: Request,
    current_user: User = Depends(require_recruiter_or_admin),
    db: Session = Depends(get_db),
):
    job = db.query(JobRequirement).filter(JobRequirement.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job requirement not found")

    data = payload.model_dump(exclude_unset=True)
    if "required_skills" in data and data["required_skills"] is not None:
        data["required_skills"] = normalize_skills_list(data["required_skills"])
    if "optional_skills" in data and data["optional_skills"] is not None:
        data["optional_skills"] = normalize_skills_list(data["optional_skills"])

    for k, v in data.items():
        setattr(job, k, v)
    db.commit()
    db.refresh(job)
    _run_job_matching(db, job)
    record_audit_log(db, "job_updated", "job_requirement", job.id, user_id=current_user.id, request=request)
    return JobOut.model_validate(job)


@router.delete("/api/jobs/{job_id}")
def delete_job(
    job_id: int,
    request: Request,
    current_user: User = Depends(require_recruiter_or_admin),
    db: Session = Depends(get_db),
):
    job = db.query(JobRequirement).filter(JobRequirement.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job requirement not found")
    db.delete(job)
    db.commit()
    record_audit_log(db, "job_deleted", "job_requirement", job_id, user_id=current_user.id, request=request)
    return {"deleted": True, "id": job_id}


@router.post("/api/jobs/{job_id}/match")
def match_candidates_to_job(
    job_id: int,
    current_user: User = Depends(require_recruiter_or_admin),
    db: Session = Depends(get_db),
):
    job = db.query(JobRequirement).filter(JobRequirement.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job requirement not found")
    matches = _run_job_matching(db, job)
    return {"job_id": job.id, "total_matched": len(matches), "matches": matches}
