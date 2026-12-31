import math
from typing import List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile, status
from sqlalchemy import asc, desc, or_
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import (
    Candidate,
    CandidateSkill,
    ContactPermission,
    SavedSearch,
    SearchHistory,
    User,
)
from app.schemas import (
    CandidateApplicationIn,
    CandidateCreate,
    CandidateOut,
    CandidateUpdate,
    DeduplicateRequest,
    PaginatedCandidates,
    SavedSearchCreate,
)
from app.security import (
    get_current_user,
    record_audit_log,
    require_recruiter_or_admin,
)
from app.services.catalog import normalize_skills_list
from app.services.deduplication import (
    find_exact_duplicate,
    merge_candidates,
    normalize_email,
    normalize_profile_url,
    scan_duplicates,
)
from app.services.discovery import create_candidate_record, import_candidates_from_tabular
from app.services.resume_parser import save_private_resume
from app.services.verification import verify_email_address

router = APIRouter(tags=["Candidates"])


@router.get("/api/candidates", response_model=PaginatedCandidates)
def list_candidates(
    q: Optional[str] = Query(default=None),
    name: Optional[str] = Query(default=None),
    job_title: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    include_all_skills: Optional[str] = Query(default=None),
    include_any_skills: Optional[str] = Query(default=None),
    exclude_skills: Optional[str] = Query(default=None),
    min_experience: Optional[float] = Query(default=None),
    max_experience: Optional[float] = Query(default=None),
    current_location: Optional[str] = Query(default=None),
    preferred_location: Optional[str] = Query(default=None),
    current_company: Optional[str] = Query(default=None),
    education: Optional[str] = Query(default=None),
    source: Optional[str] = Query(default=None),
    verification_status: Optional[str] = Query(default=None),
    min_score: Optional[float] = Query(default=None),
    has_resume: Optional[bool] = Query(default=None),
    logic: str = Query(default="AND"),
    sort_by: str = Query(default="created_at"),
    sort_dir: str = Query(default="desc"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    record_history: bool = Query(default=False),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(Candidate).filter(Candidate.is_archived == False)

    if q:
        like_q = f"%{q.strip()}%"
        query = query.filter(
            or_(
                Candidate.full_name.ilike(like_q),
                Candidate.current_job_title.ilike(like_q),
                Candidate.current_company.ilike(like_q),
                Candidate.current_location.ilike(like_q),
                Candidate.professional_summary.ilike(like_q),
            )
        )
    if name:
        query = query.filter(Candidate.full_name.ilike(f"%{name.strip()}%"))
    if job_title:
        query = query.filter(Candidate.current_job_title.ilike(f"%{job_title.strip()}%"))
    if category:
        query = query.filter(Candidate.primary_category == category)
    if min_experience is not None:
        query = query.filter(Candidate.experience_years >= min_experience)
    if max_experience is not None:
        query = query.filter(Candidate.experience_years <= max_experience)
    if current_location:
        query = query.filter(Candidate.current_location.ilike(f"%{current_location.strip()}%"))
    if preferred_location:
        query = query.filter(
            or_(
                Candidate.preferred_location.ilike(f"%{preferred_location.strip()}%"),
                Candidate.current_location.ilike(f"%{preferred_location.strip()}%"),
            )
        )
    if current_company:
        query = query.filter(Candidate.current_company.ilike(f"%{current_company.strip()}%"))
    if education:
        query = query.filter(Candidate.education_summary.ilike(f"%{education.strip()}%"))
    if source:
        query = query.filter(Candidate.source_name.ilike(f"%{source.strip()}%"))
    if verification_status:
        query = query.filter(Candidate.verification_status == verification_status)
    if min_score is not None:
        query = query.filter(Candidate.match_score >= min_score)
    if has_resume is True:
        query = query.filter(Candidate.resume_file_path.isnot(None))
    elif has_resume is False:
        query = query.filter(Candidate.resume_file_path.is_(None))

    all_matching = query.all()

    # Skill filtering in Python for reliable cross-DB (MySQL + SQLite) JSON array matching
    req_all = [s.strip().lower() for s in (include_all_skills or "").split(",") if s.strip()]
    req_any = [s.strip().lower() for s in (include_any_skills or "").split(",") if s.strip()]
    excl = [s.strip().lower() for s in (exclude_skills or "").split(",") if s.strip()]

    if req_all or req_any or excl:
        filtered = []
        for c in all_matching:
            c_skills = {s.lower() for s in (c.skills or [])}
            if req_all and not all(sk in c_skills for sk in req_all):
                continue
            if req_any and not any(sk in c_skills for sk in req_any):
                continue
            if excl and any(sk in c_skills for sk in excl):
                continue
            filtered.append(c)
        all_matching = filtered

    # Sorting
    reverse = sort_dir.lower() == "desc"
    sort_key_map = {
        "created_at": lambda c: c.created_at,
        "match_score": lambda c: c.match_score,
        "experience_years": lambda c: c.experience_years,
        "full_name": lambda c: (c.full_name or "").lower(),
    }
    key_fn = sort_key_map.get(sort_by, sort_key_map["created_at"])
    all_matching.sort(key=key_fn, reverse=reverse)

    total = len(all_matching)
    total_pages = max(1, math.ceil(total / page_size))
    start = (page - 1) * page_size
    items = all_matching[start : start + page_size]

    if record_history:
        db.add(SearchHistory(
            user_id=current_user.id,
            search_type="candidate_search",
            query_text=q or job_title or include_all_skills or include_any_skills or "",
            filters={
                "category": category,
                "include_all_skills": req_all,
                "include_any_skills": req_any,
                "exclude_skills": excl,
                "min_experience": min_experience,
                "max_experience": max_experience,
                "current_location": current_location,
            },
            result_count=total,
        ))
        db.commit()

    return PaginatedCandidates(
        items=[CandidateOut.model_validate(c) for c in items],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.post("/api/candidates", response_model=CandidateOut, status_code=status.HTTP_201_CREATED)
def create_candidate(
    payload: CandidateCreate,
    request: Request,
    current_user: User = Depends(require_recruiter_or_admin),
    db: Session = Depends(get_db),
):
    dup = find_exact_duplicate(
        db,
        email=payload.email,
        profile_url=payload.professional_profile_url,
        linkedin_url=payload.linkedin_url,
        source_candidate_id=payload.source_candidate_id,
    )
    if dup:
        raise HTTPException(
            status_code=409,
            detail=f"Duplicate candidate detected: Candidate #{dup[0].id} ({dup[0].full_name}) matched on {dup[1]}",
        )

    cand = create_candidate_record(db, payload.model_dump())
    record_audit_log(db, "candidate_created", "candidate", cand.id, user_id=current_user.id, request=request)
    return CandidateOut.model_validate(cand)


@router.get("/api/candidates/{candidate_id}", response_model=CandidateOut)
def get_candidate(
    candidate_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cand = db.query(Candidate).filter(Candidate.id == candidate_id, Candidate.is_archived == False).first()
    if not cand:
        raise HTTPException(status_code=404, detail="Candidate not found")
    return CandidateOut.model_validate(cand)


@router.put("/api/candidates/{candidate_id}", response_model=CandidateOut)
def update_candidate(
    candidate_id: int,
    payload: CandidateUpdate,
    request: Request,
    current_user: User = Depends(require_recruiter_or_admin),
    db: Session = Depends(get_db),
):
    cand = db.query(Candidate).filter(Candidate.id == candidate_id, Candidate.is_archived == False).first()
    if not cand:
        raise HTTPException(status_code=404, detail="Candidate not found")

    data = payload.model_dump(exclude_unset=True)
    if "skills" in data and data["skills"] is not None:
        data["skills"] = normalize_skills_list(data["skills"])
        db.query(CandidateSkill).filter(CandidateSkill.candidate_id == cand.id).delete()
        for sk in data["skills"]:
            db.add(CandidateSkill(candidate_id=cand.id, skill_name=sk, normalized_name=sk.lower(), source="manual"))

    if "email" in data:
        cand.normalized_email = normalize_email(data["email"])
        ver = verify_email_address(data["email"])
        cand.verification_status = data.get("verification_status") or ver["verification_status"]

    if "professional_profile_url" in data or "linkedin_url" in data:
        url = data.get("professional_profile_url") or data.get("linkedin_url") or cand.professional_profile_url
        cand.normalized_profile_url = normalize_profile_url(url)

    for k, v in data.items():
        setattr(cand, k, v)

    db.commit()
    db.refresh(cand)
    record_audit_log(db, "candidate_updated", "candidate", cand.id, user_id=current_user.id, request=request)
    return CandidateOut.model_validate(cand)


@router.delete("/api/candidates/{candidate_id}")
def delete_candidate(
    candidate_id: int,
    request: Request,
    current_user: User = Depends(require_recruiter_or_admin),
    db: Session = Depends(get_db),
):
    cand = db.query(Candidate).filter(Candidate.id == candidate_id).first()
    if not cand:
        raise HTTPException(status_code=404, detail="Candidate not found")
    db.delete(cand)
    db.commit()
    record_audit_log(db, "candidate_deleted", "candidate", candidate_id, user_id=current_user.id, request=request)
    return {"deleted": True, "id": candidate_id}


@router.post("/api/candidates/import")
async def import_candidates(
    request: Request,
    file: UploadFile = File(...),
    source_name: str = Form(default="CSV/XLSX Import"),
    current_user: User = Depends(require_recruiter_or_admin),
    db: Session = Depends(get_db),
):
    content = await file.read()
    try:
        summary = import_candidates_from_tabular(db, content, file.filename or "import.csv", source_name)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    record_audit_log(
        db,
        "candidates_imported",
        "candidate",
        user_id=current_user.id,
        details={"filename": file.filename, "successful": summary["successful"], "duplicates": summary["duplicates"]},
        request=request,
    )
    return summary


@router.post("/api/candidates/deduplicate")
def deduplicate_candidates(
    payload: DeduplicateRequest,
    request: Request,
    current_user: User = Depends(require_recruiter_or_admin),
    db: Session = Depends(get_db),
):
    if payload.merge_source_id and payload.merge_target_id:
        try:
            merged = merge_candidates(db, payload.merge_source_id, payload.merge_target_id, current_user.id)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
        return {"merged": True, "target": CandidateOut.model_validate(merged)}

    report = scan_duplicates(db)
    auto_merged = 0
    if payload.auto_merge_exact:
        for grp in report["exact_duplicates"]:
            try:
                merge_candidates(db, grp["duplicate_id"], grp["primary_id"], current_user.id)
                auto_merged += 1
            except ValueError:
                continue
        report = scan_duplicates(db)

    report["auto_merged"] = auto_merged
    return report


# Public Candidate Application Form (Source 4)
@router.post("/api/apply", status_code=status.HTTP_201_CREATED)
def public_candidate_application(
    payload: CandidateApplicationIn,
    request: Request,
    db: Session = Depends(get_db),
):
    dup = find_exact_duplicate(db, email=payload.email, linkedin_url=payload.linkedin_url)
    if dup:
        raise HTTPException(status_code=409, detail="An application with this email or profile already exists.")

    cand = create_candidate_record(
        db,
        {
            "full_name": payload.full_name,
            "email": payload.email,
            "phone": payload.phone,
            "current_job_title": payload.current_job_title,
            "experience_years": payload.experience_years,
            "current_location": payload.current_city,
            "preferred_location": payload.preferred_city or payload.current_city,
            "skills": payload.skills,
            "linkedin_url": payload.linkedin_url,
            "professional_profile_url": payload.linkedin_url,
            "primary_category": payload.preferred_job_category,
            "source_name": "Candidate Application Form",
            "source_reference": "Public Application Portal",
            "consent_status": "Granted" if payload.consent_processing else "Pending",
        },
    )
    if payload.consent_email:
        db.add(ContactPermission(
            candidate_id=cand.id,
            channel="email",
            lawful_basis="application_form",
            is_granted=True,
            source="Candidate Application Form",
        ))
        db.commit()

    record_audit_log(db, "public_application_submitted", "candidate", cand.id, request=request)
    return {"submitted": True, "candidate_id": cand.id, "message": "Application received successfully."}


# Saved Searches
@router.get("/api/saved-searches")
def list_saved_searches(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return db.query(SavedSearch).filter(SavedSearch.user_id == current_user.id).order_by(SavedSearch.created_at.desc()).all()


@router.post("/api/saved-searches", status_code=status.HTTP_201_CREATED)
def create_saved_search(
    payload: SavedSearchCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    s = SavedSearch(user_id=current_user.id, name=payload.name, filters=payload.filters)
    db.add(s)
    db.commit()
    db.refresh(s)
    return s


@router.get("/api/search-history")
def list_search_history(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return (
        db.query(SearchHistory)
        .order_by(SearchHistory.searched_at.desc())
        .limit(100)
        .all()
    )
