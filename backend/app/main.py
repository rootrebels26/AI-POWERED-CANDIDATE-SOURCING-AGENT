import logging
import time
from collections import defaultdict
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import get_settings
from app.database import Base, SessionLocal, engine
from app.models import JobRequirement, JobSkillRequirement, User
from app.routers import (
    ai,
    auth,
    candidates,
    dashboard,
    discovery,
    export,
    integrations,
    jobs,
    outreach,
    resumes,
    shortlist,
    verification,
)
from app.security import hash_password

settings = get_settings()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("nitya_sourcing")

# Simple sliding-window rate limiter per client IP
_rate_buckets: dict[str, list[float]] = defaultdict(list)


def seed_initial_data():
    db = SessionLocal()
    try:
        admin = db.query(User).filter(User.email == settings.DEFAULT_ADMIN_EMAIL.lower()).first()
        if not admin:
            admin = User(
                email=settings.DEFAULT_ADMIN_EMAIL.lower(),
                full_name=settings.DEFAULT_ADMIN_NAME,
                hashed_password=hash_password(settings.DEFAULT_ADMIN_PASSWORD),
                role="admin",
                is_active=True,
            )
            db.add(admin)
            db.flush()

        if db.query(JobRequirement).count() == 0:
            da_job = JobRequirement(
                job_title="Senior Data Analyst",
                company="Nitya CloudTech",
                job_description="Looking for a Data Analyst proficient in SQL, Power BI, DAX, Advanced Excel, and Python for business intelligence reporting across India.",
                required_category="Data Analyst",
                required_skills=["SQL", "Power BI", "DAX", "Advanced Excel", "Python"],
                optional_skills=["Tableau", "Power Query", "PostgreSQL"],
                min_experience=2.0,
                max_experience=6.0,
                preferred_cities=["Bengaluru", "Pune", "Hyderabad", "Remote"],
                employment_type="Full-time",
                hiring_status="Open",
                created_by_id=admin.id,
            )
            de_job = JobRequirement(
                job_title="Azure Data Engineer",
                company="Nitya CloudTech",
                job_description="Seeking an Azure Data Engineer with hands-on experience in Python, SQL, PySpark, Azure Data Factory, and Azure Databricks.",
                required_category="Data Engineer",
                required_skills=["Python", "SQL", "PySpark", "Azure Data Factory", "Azure Databricks"],
                optional_skills=["Apache Spark", "Delta Lake", "Snowflake", "Apache Airflow"],
                min_experience=1.0,
                max_experience=5.0,
                preferred_cities=["Bengaluru", "Hyderabad", "Chennai", "Pune"],
                employment_type="Full-time",
                hiring_status="Open",
                created_by_id=admin.id,
            )
            db.add_all([da_job, de_job])
            db.flush()
            for sk in da_job.required_skills:
                db.add(JobSkillRequirement(job_id=da_job.id, skill_name=sk, is_required=True))
            for sk in de_job.required_skills:
                db.add(JobSkillRequirement(job_id=de_job.id, skill_name=sk, is_required=True))

        db.commit()
    finally:
        db.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    seed_initial_data()
    logger.info("Nitya CloudTech Candidate Sourcing Agent started.")
    yield


app = FastAPI(
    title=settings.APP_NAME,
    version="1.0.0",
    description="Free, open-source AI-powered Candidate Sourcing & Recruitment Intelligence Platform for Nitya CloudTech.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def rate_limit_middleware(request: Request, call_next):
    if settings.APP_ENV != "test":
        client_ip = request.client.host if request.client else "unknown"
        now = time.time()
        window = 60.0
        bucket = [ts for ts in _rate_buckets[client_ip] if now - ts < window]
        if len(bucket) >= settings.RATE_LIMIT_REQUESTS_PER_MINUTE:
            return JSONResponse(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                content={"detail": "Rate limit exceeded. Please wait a moment and try again."},
            )
        bucket.append(now)
        _rate_buckets[client_ip] = bucket
    return await call_next(request)


app.include_router(auth.router)
app.include_router(candidates.router)
app.include_router(discovery.router)
app.include_router(ai.router)
app.include_router(resumes.router)
app.include_router(verification.router)
app.include_router(jobs.router)
app.include_router(shortlist.router)
app.include_router(export.router)
app.include_router(integrations.router)
app.include_router(outreach.router)
app.include_router(dashboard.router)


@app.get("/api/health")
def health_check():
    return {"status": "healthy", "app": settings.APP_NAME}
