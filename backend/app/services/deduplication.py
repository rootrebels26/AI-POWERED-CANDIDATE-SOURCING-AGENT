import re
from difflib import SequenceMatcher
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse

from sqlalchemy.orm import Session

from app.models import Candidate, CandidateSource, CandidateSkill
from app.security import record_audit_log
from app.services.catalog import normalize_skills_list


def normalize_email(email: Optional[str]) -> Optional[str]:
    if not email:
        return None
    cleaned = email.strip().lower()
    return cleaned if "@" in cleaned else None


def normalize_profile_url(url: Optional[str]) -> Optional[str]:
    if not url:
        return None
    cleaned = url.strip().lower().rstrip("/")
    if not cleaned:
        return None
    parsed = urlparse(cleaned if "://" in cleaned else f"https://{cleaned}")
    host = parsed.netloc.replace("www.", "")
    path = parsed.path.rstrip("/")
    return f"{host}{path}" if host or path else None


def normalize_phone(phone: Optional[str]) -> Optional[str]:
    if not phone:
        return None
    digits = re.sub(r"\D", "", phone)
    if len(digits) >= 10:
        return digits[-10:]
    return digits or None


def find_exact_duplicate(
    db: Session,
    email: Optional[str] = None,
    profile_url: Optional[str] = None,
    linkedin_url: Optional[str] = None,
    source_candidate_id: Optional[str] = None,
    exclude_id: Optional[int] = None,
) -> Optional[Tuple[Candidate, str]]:
    norm_email = normalize_email(email)
    if norm_email:
        q = db.query(Candidate).filter(Candidate.normalized_email == norm_email, Candidate.is_archived == False)
        if exclude_id:
            q = q.filter(Candidate.id != exclude_id)
        match = q.first()
        if match:
            return match, "normalized_email"

    for raw_url in [profile_url, linkedin_url]:
        norm_url = normalize_profile_url(raw_url)
        if norm_url:
            q = db.query(Candidate).filter(Candidate.normalized_profile_url == norm_url, Candidate.is_archived == False)
            if exclude_id:
                q = q.filter(Candidate.id != exclude_id)
            match = q.first()
            if match:
                return match, "normalized_profile_url"

    if source_candidate_id:
        q = db.query(Candidate).filter(Candidate.source_candidate_id == source_candidate_id, Candidate.is_archived == False)
        if exclude_id:
            q = q.filter(Candidate.id != exclude_id)
        match = q.first()
        if match:
            return match, "source_candidate_id"

    return None


def _similarity(a: Optional[str], b: Optional[str]) -> float:
    if not a or not b:
        return 0.0
    return SequenceMatcher(None, a.strip().lower(), b.strip().lower()).ratio()


def scan_duplicates(db: Session) -> Dict[str, Any]:
    candidates = (
        db.query(Candidate)
        .filter(Candidate.is_archived == False)
        .order_by(Candidate.id.asc())
        .all()
    )

    exact_groups: List[Dict[str, Any]] = []
    fuzzy_suggestions: List[Dict[str, Any]] = []
    seen_pairs = set()

    for i in range(len(candidates)):
        c1 = candidates[i]
        for j in range(i + 1, len(candidates)):
            c2 = candidates[j]
            pair_key = (c1.id, c2.id)
            if pair_key in seen_pairs:
                continue

            reason = None
            if c1.normalized_email and c1.normalized_email == c2.normalized_email:
                reason = "Exact Email Match"
            elif c1.normalized_profile_url and c1.normalized_profile_url == c2.normalized_profile_url:
                reason = "Exact Profile URL Match"
            elif c1.source_candidate_id and c1.source_candidate_id == c2.source_candidate_id:
                reason = "Exact Source ID Match"

            if reason:
                seen_pairs.add(pair_key)
                exact_groups.append({
                    "primary_id": c1.id,
                    "duplicate_id": c2.id,
                    "primary_name": c1.full_name,
                    "duplicate_name": c2.full_name,
                    "reason": reason,
                    "confidence": 1.0,
                })
                continue

            name_sim = _similarity(c1.full_name, c2.full_name)
            comp_sim = _similarity(c1.current_company, c2.current_company)
            p1, p2 = normalize_phone(c1.phone), normalize_phone(c2.phone)
            phone_match = bool(p1 and p2 and p1 == p2)

            if phone_match or (name_sim >= 0.85 and (comp_sim >= 0.75 or (c1.current_location and c1.current_location == c2.current_location))):
                seen_pairs.add(pair_key)
                fuzzy_suggestions.append({
                    "primary_id": c1.id,
                    "duplicate_id": c2.id,
                    "primary_name": c1.full_name,
                    "duplicate_name": c2.full_name,
                    "name_similarity": round(name_sim, 2),
                    "company_similarity": round(comp_sim, 2),
                    "phone_match": phone_match,
                    "reason": "Phone Match" if phone_match else "Fuzzy Name & Company/Location Match",
                    "confidence": round(0.95 if phone_match else (name_sim * 0.7 + comp_sim * 0.3), 2),
                })

    return {
        "exact_duplicates": exact_groups,
        "fuzzy_suggestions": fuzzy_suggestions,
        "total_exact": len(exact_groups),
        "total_fuzzy": len(fuzzy_suggestions),
    }


def merge_candidates(
    db: Session,
    source_id: int,
    target_id: int,
    actor_user_id: Optional[int] = None,
) -> Candidate:
    if source_id == target_id:
        raise ValueError("Cannot merge a candidate into itself")

    source = db.query(Candidate).filter(Candidate.id == source_id).first()
    target = db.query(Candidate).filter(Candidate.id == target_id).first()
    if not source or not target:
        raise ValueError("Candidate not found")

    # Fill missing fields on target from source
    for field in [
        "email", "normalized_email", "phone", "current_job_title", "current_company",
        "current_location", "preferred_location", "linkedin_url", "professional_profile_url",
        "normalized_profile_url", "professional_summary", "education_summary", "resume_file_path", "resume_text",
    ]:
        if not getattr(target, field) and getattr(source, field):
            setattr(target, field, getattr(source, field))

    if source.experience_years > target.experience_years:
        target.experience_years = source.experience_years

    # Merge skills
    merged_skills = normalize_skills_list((target.skills or []) + (source.skills or []))
    target.skills = merged_skills
    existing_norm = {s.normalized_name for s in target.skill_records}
    for sk in merged_skills:
        if sk.lower() not in existing_norm:
            db.add(CandidateSkill(candidate_id=target.id, skill_name=sk, normalized_name=sk.lower(), source="merged"))

    # Preserve source references
    for src in source.sources:
        db.add(CandidateSource(
            candidate_id=target.id,
            source_name=src.source_name,
            source_url=src.source_url,
            source_reference=src.source_reference,
            source_candidate_id=src.source_candidate_id,
            retrieved_at=src.retrieved_at,
            raw_payload=src.raw_payload,
        ))
    db.add(CandidateSource(
        candidate_id=target.id,
        source_name=source.source_name,
        source_url=source.source_url,
        source_reference=f"Merged from Candidate #{source.id}",
        source_candidate_id=source.source_candidate_id,
    ))

    source.is_archived = True
    source.merged_into_id = target.id
    db.commit()
    db.refresh(target)

    record_audit_log(
        db=db,
        action="candidate_merged",
        entity_type="candidate",
        entity_id=target.id,
        user_id=actor_user_id,
        details={"merged_source_id": source.id, "target_id": target.id},
    )
    return target
