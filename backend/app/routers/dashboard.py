from collections import Counter
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import AuditLog, Candidate, RoleSkillCatalog, Shortlist, SystemSetting, User
from app.schemas import MatchingWeightsIn, RoleSkillCreate
from app.security import get_current_user, record_audit_log, require_admin
from app.services.ai_engine import get_matching_weights
from app.services.catalog import get_full_catalog

router = APIRouter(tags=["Dashboard & Settings"])


@router.get("/api/dashboard/overview")
def dashboard_overview(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    candidates = db.query(Candidate).filter(Candidate.is_archived == False).all()
    shortlisted_count = db.query(Shortlist).count()
    week_ago = datetime.now(timezone.utc) - timedelta(days=7)

    total = len(candidates)
    data_analysts = sum(1 for c in candidates if c.primary_category == "Data Analyst")
    data_engineers = sum(1 for c in candidates if c.primary_category == "Data Engineer")
    excellent = sum(1 for c in candidates if c.match_score >= 85)
    strong = sum(1 for c in candidates if 70 <= c.match_score < 85)
    verified = sum(1 for c in candidates if c.verification_status == "Verified")
    new_recent = sum(
        1 for c in candidates
        if c.created_at and (c.created_at.replace(tzinfo=timezone.utc) if c.created_at.tzinfo is None else c.created_at) >= week_ago
    )

    return {
        "total_candidates": total,
        "data_analysts": data_analysts,
        "data_engineers": data_engineers,
        "excellent_matches": excellent,
        "strong_matches": strong,
        "verified_profiles": verified,
        "shortlisted_candidates": shortlisted_count,
        "new_candidates": new_recent,
    }


@router.get("/api/dashboard/analytics")
def dashboard_analytics(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    candidates = db.query(Candidate).filter(Candidate.is_archived == False).all()

    role_counts = Counter((c.primary_category or "Other Technical") for c in candidates)
    city_counts = Counter((c.current_location or "Unknown").split(",")[0].strip() for c in candidates)
    source_counts = Counter((c.source_name or "Manual Entry") for c in candidates)

    skill_counts: Counter = Counter()
    for c in candidates:
        for sk in (c.skills or []):
            skill_counts[sk] += 1

    exp_buckets = {"0-1 yrs": 0, "1-3 yrs": 0, "3-5 yrs": 0, "5-8 yrs": 0, "8+ yrs": 0}
    for c in candidates:
        y = c.experience_years or 0
        if y < 1:
            exp_buckets["0-1 yrs"] += 1
        elif y < 3:
            exp_buckets["1-3 yrs"] += 1
        elif y < 5:
            exp_buckets["3-5 yrs"] += 1
        elif y < 8:
            exp_buckets["5-8 yrs"] += 1
        else:
            exp_buckets["8+ yrs"] += 1

    weekly_counts: Counter = Counter()
    for c in candidates:
        if c.created_at:
            dt = c.created_at
            label = dt.strftime("%Y-W%W")
            weekly_counts[label] += 1

    shortlist_entries = db.query(Shortlist).all()
    shortlist_stats = Counter(s.status for s in shortlist_entries)

    return {
        "by_role": [{"label": k, "count": v} for k, v in role_counts.most_common(10)],
        "by_city": [{"label": k, "count": v} for k, v in city_counts.most_common(10)],
        "by_skill": [{"label": k, "count": v} for k, v in skill_counts.most_common(12)],
        "experience_distribution": [{"label": k, "count": v} for k, v in exp_buckets.items()],
        "by_source": [{"label": k, "count": v} for k, v in source_counts.most_common(10)],
        "weekly_growth": [{"label": k, "count": v} for k, v in sorted(weekly_counts.items())[-8:]],
        "shortlist_stats": [{"label": k, "count": v} for k, v in shortlist_stats.items()],
    }


@router.get("/api/settings/weights")
def get_weights(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return get_matching_weights(db)


@router.put("/api/settings/weights")
def update_weights(
    payload: MatchingWeightsIn,
    request: Request,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    total = payload.skill_weight + payload.title_weight + payload.experience_weight + payload.location_weight + payload.project_weight
    if total <= 0:
        raise HTTPException(status_code=400, detail="Sum of weights must be greater than 0")

    setting = db.query(SystemSetting).filter(SystemSetting.key == "matching_weights").first()
    if not setting:
        setting = SystemSetting(key="matching_weights", value=payload.model_dump())
        db.add(setting)
    else:
        setting.value = payload.model_dump()
    db.commit()
    record_audit_log(db, "weights_updated", "settings", "matching_weights", user_id=current_user.id, request=request)
    return setting.value


@router.get("/api/settings/catalog")
def get_catalog(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return get_full_catalog(db)


@router.post("/api/settings/catalog")
def add_catalog_item(
    payload: RoleSkillCreate,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    item = RoleSkillCatalog(
        category=payload.category,
        item_type=payload.item_type,
        name=payload.name.strip(),
        is_custom=True,
    )
    db.add(item)
    db.commit()
    return get_full_catalog(db)


@router.get("/api/audit-logs")
def get_audit_logs(
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(100).all()
