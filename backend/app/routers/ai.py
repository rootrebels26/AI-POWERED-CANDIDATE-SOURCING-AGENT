from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Candidate, CandidateJobMatch, CandidateScore, JobRequirement, User
from app.schemas import AIAnalyzeRequest, AIMatchRequest, AIScoreRequest
from app.security import get_current_user
from app.services.ai_engine import (
    analyze_profile,
    classify_candidate_local,
    get_matching_weights,
    score_candidate_against_job,
)

router = APIRouter(tags=["AI Engine"])


@router.post("/api/ai/analyse")
def ai_analyse(
    payload: AIAnalyzeRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    job_title = payload.job_title or ""
    summary = payload.professional_summary or ""
    skills = list(payload.skills or [])
    exp = payload.experience_years
    education = payload.education or ""
    resume_text = payload.resume_text or ""

    cand = None
    if payload.candidate_id:
        cand = db.query(Candidate).filter(Candidate.id == payload.candidate_id).first()
        if not cand:
            raise HTTPException(status_code=404, detail="Candidate not found")
        job_title = job_title or cand.current_job_title or ""
        summary = summary or cand.professional_summary or ""
        skills = skills or (cand.skills or [])
        exp = exp if exp is not None else cand.experience_years
        education = education or cand.education_summary or ""
        resume_text = resume_text or cand.resume_text or ""

    result = analyze_profile(
        job_title=job_title,
        professional_summary=summary,
        skills=skills,
        experience_years=exp,
        education=education,
        resume_text=resume_text,
        job_description=payload.job_description or "",
        use_external_ai=payload.use_external_ai,
        db=db,
    )

    if cand:
        cand.primary_category = result["primary_category"]
        cand.secondary_categories = result["secondary_categories"]
        cand.skills = result["extracted_technical_skills"]
        cand.seniority = result["seniority"]
        if not cand.professional_summary:
            cand.professional_summary = result["profile_summary"]
        db.commit()

    return result


@router.post("/api/ai/classify")
def ai_classify(
    payload: AIAnalyzeRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return classify_candidate_local(
        job_title=payload.job_title or "",
        skills=payload.skills,
        summary=payload.professional_summary or "",
        resume_text=payload.resume_text or "",
        db=db,
    )


@router.post("/api/ai/match")
def ai_match(
    payload: AIMatchRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cand = db.query(Candidate).filter(Candidate.id == payload.candidate_id).first()
    job = db.query(JobRequirement).filter(JobRequirement.id == payload.job_id).first()
    if not cand or not job:
        raise HTTPException(status_code=404, detail="Candidate or Job Requirement not found")

    weights = get_matching_weights(db)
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

    db.add(CandidateScore(
        candidate_id=cand.id,
        job_requirement_id=job.id,
        total_score=res["total_score"],
        match_band=res["match_category"],
        skill_score=res["breakdown"]["skill_score"],
        title_score=res["breakdown"]["title_score"],
        experience_score=res["breakdown"]["experience_score"],
        location_score=res["breakdown"]["location_score"],
        project_score=res["breakdown"]["project_score"],
        matched_skills=res["matched_skills"],
        missing_skills=res["missing_skills"],
        explanation=res["explanation"],
    ))
    db.commit()
    return res


@router.post("/api/ai/score")
def ai_score(
    payload: AIScoreRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cand = db.query(Candidate).filter(Candidate.id == payload.candidate_id).first()
    if not cand:
        raise HTTPException(status_code=404, detail="Candidate not found")

    weights = get_matching_weights(db)
    res = score_candidate_against_job(
        candidate_title=cand.current_job_title or "",
        candidate_skills=cand.skills or [],
        candidate_experience=cand.experience_years,
        candidate_location=cand.current_location or "",
        candidate_preferred_location=cand.preferred_location or "",
        candidate_summary=cand.professional_summary or "",
        candidate_resume_text=cand.resume_text or "",
        job_title=payload.target_title,
        required_skills=payload.required_skills,
        optional_skills=payload.optional_skills,
        min_experience=payload.min_experience,
        max_experience=payload.max_experience,
        preferred_cities=payload.preferred_cities,
        job_description=payload.job_description,
        weights=weights,
    )
    cand.match_score = res["total_score"]
    db.commit()
    return res
