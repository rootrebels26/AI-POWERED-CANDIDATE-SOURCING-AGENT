import io
import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

import httpx
import pandas as pd
from email_validator import EmailNotValidError, validate_email
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import Candidate, CandidateSkill, CandidateSource, IntegrationAccount
from app.security import decrypt_dict
from app.services.ai_engine import classify_candidate_local, determine_seniority
from app.services.catalog import normalize_skills_list
from app.services.deduplication import find_exact_duplicate, normalize_email, normalize_profile_url
from app.services.verification import verify_email_address

settings = get_settings()


class PublicSourceAdapter:
    """
    Configurable adapter for explicitly permitted, public developer/professional APIs
    (e.g., GitHub Public API). Never scrapes restricted LinkedIn pages or bypasses CAPTCHAs.
    """

    def search(
        self,
        query: str = "",
        target_role: str = "",
        location: str = "India",
        skills: Optional[List[str]] = None,
        limit: int = 15,
    ) -> Dict[str, Any]:
        skills = skills or []
        terms = [t for t in [query, target_role] + skills[:3] if t and t.strip()]
        q_str = " ".join(terms) if terms else "data engineer"
        if location:
            q_str = f"{q_str} location:{location}"

        results: List[Dict[str, Any]] = []
        retrieved_at = datetime.now(timezone.utc).isoformat()
        source_note = "GitHub Public Users API (permitted public interface)"

        try:
            with httpx.Client(timeout=8.0, headers={"Accept": "application/vnd.github+json", "User-Agent": "NityaCloudTech-SourcingAgent"}) as client:
                resp = client.get(
                    "https://api.github.com/search/users",
                    params={"q": q_str, "per_page": min(limit, 20)},
                )
                if resp.status_code == 200:
                    items = resp.json().get("items", [])
                    for item in items:
                        login = item.get("login", "")
                        html_url = item.get("html_url", "")
                        results.append({
                            "full_name": login,
                            "current_job_title": target_role or "Technical Candidate",
                            "current_location": location,
                            "skills": normalize_skills_list(skills),
                            "professional_profile_url": html_url,
                            "source_name": "GitHub Public API",
                            "source_url": html_url,
                            "source_candidate_id": f"github:{item.get('id')}",
                            "source_reference": source_note,
                            "retrieved_at": retrieved_at,
                            "consent_status": "Public Profile - Outreach Requires Approval",
                        })
                    return {"status": "ok", "provider": "github_public", "results": results, "note": source_note}
                elif resp.status_code == 403:
                    return {
                        "status": "rate_limited",
                        "provider": "github_public",
                        "results": [],
                        "note": "Public API rate limit reached. Try again later or import via CSV/Manual entry.",
                    }
        except Exception as exc:
            return {
                "status": "offline_or_unreachable",
                "provider": "github_public",
                "results": [],
                "note": f"Public source unreachable: {str(exc)}",
            }

        return {"status": "ok", "provider": "github_public", "results": results, "note": source_note}


class ApolloAdapter:
    """
    Optional Apollo.io People Search connector.
    System operates normally when Apollo credentials are missing.
    """

    BASE_URL = "https://api.apollo.io/v1/mixed_people/search"

    def _get_api_key(self, db: Session) -> Optional[str]:
        acc = db.query(IntegrationAccount).filter(IntegrationAccount.provider == "apollo").first()
        if acc and acc.is_enabled and acc.encrypted_credentials:
            creds = decrypt_dict(acc.encrypted_credentials)
            if creds.get("api_key"):
                return creds["api_key"]
        return settings.APOLLO_API_KEY or None

    def test_connection(self, api_key: str) -> Dict[str, Any]:
        if not api_key:
            return {"status": "Not Connected", "ok": False, "detail": "Apollo API key is missing."}
        try:
            with httpx.Client(timeout=10.0) as client:
                resp = client.post(
                    self.BASE_URL,
                    headers={"Content-Type": "application/json", "Cache-Control": "no-cache", "X-Api-Key": api_key},
                    json={"page": 1, "per_page": 1, "person_titles": ["Data Engineer"]},
                )
                if resp.status_code == 200:
                    return {"status": "Connected", "ok": True, "detail": "Apollo API authenticated successfully."}
                if resp.status_code in (401, 403):
                    return {"status": "Authentication Failed", "ok": False, "detail": "Invalid Apollo API key or insufficient plan permissions."}
                if resp.status_code == 429:
                    return {"status": "Quota Exhausted", "ok": False, "detail": "Apollo rate limit or credit quota exceeded."}
                return {"status": "Authentication Failed", "ok": False, "detail": f"Apollo returned HTTP {resp.status_code}"}
        except Exception as exc:
            return {"status": "Not Connected", "ok": False, "detail": f"Connection error: {str(exc)}"}

    def search(
        self,
        db: Session,
        job_titles: Optional[List[str]] = None,
        locations: Optional[List[str]] = None,
        skills: Optional[List[str]] = None,
        page: int = 1,
        per_page: int = 10,
        enrich_emails: bool = False,
    ) -> Dict[str, Any]:
        api_key = self._get_api_key(db)
        if not api_key:
            return {
                "status": "Not Connected",
                "results": [],
                "total_entries": 0,
                "credits_used": 0,
                "message": "Apollo API key is not configured. Add it in Integrations or use free local discovery/CSV import.",
            }

        payload: Dict[str, Any] = {
            "page": page,
            "per_page": min(per_page, 50),
        }
        if job_titles:
            payload["person_titles"] = job_titles
        if locations:
            payload["person_locations"] = locations
        if skills:
            payload["q_keywords"] = " ".join(skills)

        try:
            with httpx.Client(timeout=15.0) as client:
                resp = client.post(
                    self.BASE_URL,
                    headers={"Content-Type": "application/json", "Cache-Control": "no-cache", "X-Api-Key": api_key},
                    json=payload,
                )
                if resp.status_code in (401, 403):
                    return {"status": "Authentication Failed", "results": [], "message": "Apollo authentication failed."}
                if resp.status_code == 429:
                    return {"status": "Quota Exhausted", "results": [], "message": "Apollo rate limit or free credit quota exhausted."}
                resp.raise_for_status()
                data = resp.json()
        except httpx.HTTPError as exc:
            return {"status": "Error", "results": [], "message": f"Apollo request failed: {str(exc)}"}

        people = data.get("people", []) or []
        pagination = data.get("pagination", {}) or {}
        retrieved_at = datetime.now(timezone.utc).isoformat()
        results: List[Dict[str, Any]] = []

        for p in people:
            org = p.get("organization") or {}
            email = p.get("email") if enrich_emails else None
            city = p.get("city") or ""
            country = p.get("country") or ""
            loc = ", ".join(x for x in [city, country] if x)
            results.append({
                "full_name": p.get("name") or f"{p.get('first_name', '')} {p.get('last_name', '')}".strip() or "Unknown",
                "email": email,
                "current_job_title": p.get("title"),
                "current_company": org.get("name"),
                "current_location": loc or "India",
                "linkedin_url": p.get("linkedin_url"),
                "professional_profile_url": p.get("linkedin_url"),
                "skills": normalize_skills_list(skills or []),
                "source_name": "Apollo.io",
                "source_url": p.get("linkedin_url"),
                "source_candidate_id": f"apollo:{p.get('id')}" if p.get("id") else None,
                "source_reference": f"Apollo Search (page {page})",
                "retrieved_at": retrieved_at,
            })

        return {
            "status": "Connected",
            "results": results,
            "total_entries": pagination.get("total_entries", len(results)),
            "page": page,
            "per_page": per_page,
            "credits_used": len(results) if enrich_emails else 0,
            "message": f"Retrieved {len(results)} profiles from Apollo.io",
        }


def _is_valid_url(url: Optional[str]) -> bool:
    if not url or not str(url).strip():
        return True
    try:
        parsed = urlparse(str(url).strip())
        return parsed.scheme in ("http", "https") and bool(parsed.netloc)
    except Exception:
        return False


def create_candidate_record(db: Session, data: Dict[str, Any]) -> Candidate:
    skills = normalize_skills_list(data.get("skills") or [])
    cls_res = classify_candidate_local(
        job_title=data.get("current_job_title") or "",
        skills=skills,
        summary=data.get("professional_summary") or "",
        resume_text=data.get("resume_text") or "",
        db=db,
    )
    exp = float(data.get("experience_years") or 0.0)
    primary_cat = data.get("primary_category") or cls_res["primary_category"]
    merged_skills = normalize_skills_list(skills + cls_res["extracted_skills"])
    seniority = data.get("seniority") or determine_seniority(exp, data.get("current_job_title") or "")

    email = data.get("email")
    profile_url = data.get("professional_profile_url") or data.get("linkedin_url")
    ver_res = verify_email_address(email)

    cand = Candidate(
        full_name=data["full_name"].strip(),
        email=email.strip() if email else None,
        normalized_email=normalize_email(email),
        phone=data.get("phone"),
        current_job_title=data.get("current_job_title"),
        current_company=data.get("current_company"),
        experience_years=exp,
        current_location=data.get("current_location"),
        preferred_location=data.get("preferred_location"),
        primary_category=primary_cat,
        secondary_categories=data.get("secondary_categories") or cls_res["secondary_categories"],
        skills=merged_skills,
        professional_summary=data.get("professional_summary"),
        education_summary=data.get("education_summary"),
        seniority=seniority,
        linkedin_url=data.get("linkedin_url"),
        professional_profile_url=profile_url,
        normalized_profile_url=normalize_profile_url(profile_url),
        source_name=data.get("source_name") or "Manual Entry",
        source_url=data.get("source_url") or profile_url,
        source_reference=data.get("source_reference"),
        source_candidate_id=data.get("source_candidate_id"),
        verification_status=ver_res["verification_status"],
        consent_status=data.get("consent_status") or "Pending",
        outreach_status="Not Contacted",
    )
    db.add(cand)
    db.flush()

    for sk in merged_skills:
        db.add(CandidateSkill(
            candidate_id=cand.id,
            skill_name=sk,
            normalized_name=sk.lower(),
            source="extracted",
        ))

    db.add(CandidateSource(
        candidate_id=cand.id,
        source_name=cand.source_name,
        source_url=cand.source_url,
        source_reference=cand.source_reference,
        source_candidate_id=cand.source_candidate_id,
    ))
    db.commit()
    db.refresh(cand)
    return cand


def import_candidates_from_tabular(
    db: Session,
    file_bytes: bytes,
    filename: str,
    default_source_name: str = "CSV/XLSX Import",
) -> Dict[str, Any]:
    lower = filename.lower()
    if lower.endswith(".csv"):
        df = pd.read_csv(io.BytesIO(file_bytes))
    elif lower.endswith(".xlsx") or lower.endswith(".xls"):
        df = pd.read_excel(io.BytesIO(file_bytes))
    else:
        raise ValueError("Unsupported file format. Please upload .csv or .xlsx")

    df.columns = [str(c).strip().lower().replace(" ", "_") for c in df.columns]

    successful = 0
    skipped = 0
    invalid = 0
    duplicates = 0
    errors: List[Dict[str, Any]] = []
    created_ids: List[int] = []

    for idx, row in df.iterrows():
        row_num = int(idx) + 2
        row_dict = {k: (None if pd.isna(v) else v) for k, v in row.to_dict().items()}

        full_name = str(row_dict.get("full_name") or row_dict.get("name") or "").strip()
        if not full_name:
            invalid += 1
            errors.append({"row": row_num, "reason": "Missing required field: full_name"})
            continue

        email_raw = row_dict.get("email")
        email = str(email_raw).strip() if email_raw else None
        if email:
            try:
                validate_email(email, check_deliverability=False)
            except EmailNotValidError:
                invalid += 1
                errors.append({"row": row_num, "name": full_name, "reason": f"Invalid email format: {email}"})
                continue

        linkedin_url = str(row_dict.get("linkedin_url") or "").strip() or None
        profile_url = str(row_dict.get("professional_profile_url") or row_dict.get("profile_url") or "").strip() or linkedin_url
        if not _is_valid_url(linkedin_url) or not _is_valid_url(profile_url):
            invalid += 1
            errors.append({"row": row_num, "name": full_name, "reason": "Invalid profile URL format"})
            continue

        exp_raw = row_dict.get("experience_years") or row_dict.get("experience") or 0
        try:
            exp_val = float(re.sub(r"[^\d.]", "", str(exp_raw))) if exp_raw not in (None, "") else 0.0
            if exp_val < 0 or exp_val > 60:
                raise ValueError("out of range")
        except Exception:
            invalid += 1
            errors.append({"row": row_num, "name": full_name, "reason": f"Invalid experience value: {exp_raw}"})
            continue

        skills_raw = row_dict.get("technical_skills") or row_dict.get("skills") or ""
        skills_list = [s.strip() for s in re.split(r"[,;|]", str(skills_raw)) if s.strip()]

        dup = find_exact_duplicate(db, email=email, profile_url=profile_url, linkedin_url=linkedin_url)
        if dup:
            duplicates += 1
            skipped += 1
            errors.append({"row": row_num, "name": full_name, "reason": f"Duplicate of Candidate #{dup[0].id} ({dup[1]})"})
            continue

        cand = create_candidate_record(
            db,
            {
                "full_name": full_name,
                "email": email,
                "phone": str(row_dict.get("phone")).strip() if row_dict.get("phone") else None,
                "current_job_title": str(row_dict.get("current_job_title") or row_dict.get("job_title") or "").strip() or None,
                "current_company": str(row_dict.get("current_company") or row_dict.get("company") or "").strip() or None,
                "experience_years": exp_val,
                "current_location": str(row_dict.get("current_location") or row_dict.get("city") or row_dict.get("location") or "").strip() or None,
                "preferred_location": str(row_dict.get("preferred_location") or row_dict.get("preferred_city") or "").strip() or None,
                "skills": skills_list,
                "linkedin_url": linkedin_url,
                "professional_profile_url": profile_url,
                "source_name": str(row_dict.get("source_name") or default_source_name),
                "source_url": str(row_dict.get("source_url") or "").strip() or profile_url,
                "source_reference": str(row_dict.get("source_reference") or filename),
            },
        )
        successful += 1
        created_ids.append(cand.id)

    return {
        "total_rows": len(df),
        "successful": successful,
        "skipped": skipped,
        "invalid": invalid,
        "duplicates": duplicates,
        "created_ids": created_ids,
        "errors": errors[:50],
    }
