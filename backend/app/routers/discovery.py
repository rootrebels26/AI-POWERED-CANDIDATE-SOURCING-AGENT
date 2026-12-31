from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import SearchHistory, User
from app.schemas import ApolloSearchRequest, DiscoveryImportRequest, DiscoverySearchRequest
from app.security import get_current_user, record_audit_log, require_recruiter_or_admin
from app.services.deduplication import find_exact_duplicate
from app.services.discovery import ApolloAdapter, PublicSourceAdapter, create_candidate_record

router = APIRouter(tags=["Discovery"])


@router.post("/api/discovery/search")
def discovery_search(
    payload: DiscoverySearchRequest,
    current_user: User = Depends(require_recruiter_or_admin),
    db: Session = Depends(get_db),
):
    adapter = PublicSourceAdapter()
    res = adapter.search(
        query=payload.query,
        target_role=payload.target_role,
        location=payload.location,
        skills=payload.skills,
        limit=payload.limit,
    )
    db.add(SearchHistory(
        user_id=current_user.id,
        search_type="public_discovery",
        query_text=f"{payload.query} {payload.target_role}".strip(),
        filters=payload.model_dump(),
        result_count=len(res.get("results", [])),
    ))
    db.commit()
    return res


@router.post("/api/discovery/apollo")
def discovery_apollo(
    payload: ApolloSearchRequest,
    current_user: User = Depends(require_recruiter_or_admin),
    db: Session = Depends(get_db),
):
    adapter = ApolloAdapter()
    res = adapter.search(
        db=db,
        job_titles=payload.job_titles,
        locations=payload.locations,
        skills=payload.skills,
        page=payload.page,
        per_page=payload.per_page,
        enrich_emails=payload.enrich_emails,
    )
    db.add(SearchHistory(
        user_id=current_user.id,
        search_type="apollo_discovery",
        query_text=", ".join(payload.job_titles),
        filters=payload.model_dump(),
        result_count=len(res.get("results", [])),
    ))
    db.commit()
    return res


@router.post("/api/discovery/import")
def discovery_import(
    payload: DiscoveryImportRequest,
    request: Request,
    current_user: User = Depends(require_recruiter_or_admin),
    db: Session = Depends(get_db),
):
    imported = 0
    duplicates = 0
    created_ids = []
    for item in payload.candidates:
        d = item.model_dump()
        d["source_name"] = d.get("source_name") or payload.source_name
        dup = find_exact_duplicate(
            db,
            email=d.get("email"),
            profile_url=d.get("professional_profile_url"),
            linkedin_url=d.get("linkedin_url"),
            source_candidate_id=d.get("source_candidate_id"),
        )
        if dup:
            duplicates += 1
            continue
        cand = create_candidate_record(db, d)
        imported += 1
        created_ids.append(cand.id)

    record_audit_log(
        db,
        "discovery_imported",
        "candidate",
        user_id=current_user.id,
        details={"source_name": payload.source_name, "imported": imported, "duplicates": duplicates},
        request=request,
    )
    return {"imported": imported, "duplicates": duplicates, "created_ids": created_ids}


@router.get("/api/discovery/history")
def discovery_history(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return (
        db.query(SearchHistory)
        .filter(SearchHistory.search_type.in_(["public_discovery", "apollo_discovery"]))
        .order_by(SearchHistory.searched_at.desc())
        .limit(50)
        .all()
    )
