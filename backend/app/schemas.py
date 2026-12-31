from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field


# -------------------- Auth & Users --------------------
class UserCreate(BaseModel):
    email: EmailStr
    full_name: str = Field(..., min_length=2, max_length=255)
    password: str = Field(..., min_length=6, max_length=128)
    role: str = Field(default="recruiter", pattern="^(admin|recruiter|viewer)$")


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class UserUpdate(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=255)
    role: Optional[str] = Field(default=None, pattern="^(admin|recruiter|viewer)$")
    is_active: Optional[bool] = None


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    full_name: str
    role: str
    is_active: bool
    created_at: datetime


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


# -------------------- Candidates --------------------
class CandidateBase(BaseModel):
    full_name: str = Field(..., min_length=1, max_length=255)
    email: Optional[str] = None
    phone: Optional[str] = None
    current_job_title: Optional[str] = None
    current_company: Optional[str] = None
    experience_years: float = Field(default=0.0, ge=0.0, le=60.0)
    current_location: Optional[str] = None
    preferred_location: Optional[str] = None
    primary_category: Optional[str] = None
    secondary_categories: List[str] = Field(default_factory=list)
    skills: List[str] = Field(default_factory=list)
    professional_summary: Optional[str] = None
    education_summary: Optional[str] = None
    seniority: Optional[str] = None
    linkedin_url: Optional[str] = None
    professional_profile_url: Optional[str] = None
    source_name: str = "Manual Entry"
    source_url: Optional[str] = None
    source_reference: Optional[str] = None
    source_candidate_id: Optional[str] = None
    consent_status: str = "Pending"


class CandidateCreate(CandidateBase):
    pass


class CandidateUpdate(BaseModel):
    full_name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    current_job_title: Optional[str] = None
    current_company: Optional[str] = None
    experience_years: Optional[float] = Field(default=None, ge=0.0, le=60.0)
    current_location: Optional[str] = None
    preferred_location: Optional[str] = None
    primary_category: Optional[str] = None
    secondary_categories: Optional[List[str]] = None
    skills: Optional[List[str]] = None
    professional_summary: Optional[str] = None
    education_summary: Optional[str] = None
    seniority: Optional[str] = None
    linkedin_url: Optional[str] = None
    professional_profile_url: Optional[str] = None
    source_name: Optional[str] = None
    source_url: Optional[str] = None
    source_reference: Optional[str] = None
    verification_status: Optional[str] = None
    consent_status: Optional[str] = None
    outreach_status: Optional[str] = None


class CandidateSourceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    source_name: str
    source_url: Optional[str] = None
    source_reference: Optional[str] = None
    retrieved_at: datetime


class CandidateOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    email: Optional[str] = None
    phone: Optional[str] = None
    current_job_title: Optional[str] = None
    current_company: Optional[str] = None
    experience_years: float
    current_location: Optional[str] = None
    preferred_location: Optional[str] = None
    primary_category: Optional[str] = None
    secondary_categories: List[str] = Field(default_factory=list)
    skills: List[str] = Field(default_factory=list)
    professional_summary: Optional[str] = None
    education_summary: Optional[str] = None
    seniority: Optional[str] = None
    linkedin_url: Optional[str] = None
    professional_profile_url: Optional[str] = None
    resume_file_path: Optional[str] = None
    source_name: str
    source_url: Optional[str] = None
    source_reference: Optional[str] = None
    match_score: float
    verification_status: str
    consent_status: str
    outreach_status: str
    created_at: datetime
    updated_at: datetime


class PaginatedCandidates(BaseModel):
    items: List[CandidateOut]
    total: int
    page: int
    page_size: int
    total_pages: int


class CandidateApplicationIn(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=255)
    email: EmailStr
    phone: Optional[str] = None
    current_job_title: str = Field(..., min_length=2, max_length=255)
    experience_years: float = Field(default=0.0, ge=0.0, le=50.0)
    current_city: str = Field(..., min_length=2, max_length=255)
    preferred_city: Optional[str] = None
    skills: List[str] = Field(default_factory=list)
    linkedin_url: Optional[str] = None
    preferred_job_category: str = Field(default="Data Analyst")
    consent_email: bool = True
    consent_processing: bool = True


# -------------------- Deduplication --------------------
class DeduplicateRequest(BaseModel):
    auto_merge_exact: bool = False
    merge_source_id: Optional[int] = None
    merge_target_id: Optional[int] = None


# -------------------- Discovery --------------------
class DiscoverySearchRequest(BaseModel):
    query: str = ""
    target_role: str = ""
    location: str = "India"
    skills: List[str] = Field(default_factory=list)
    source_provider: str = "public_directory"
    limit: int = Field(default=20, ge=1, le=100)


class ApolloSearchRequest(BaseModel):
    job_titles: List[str] = Field(default_factory=list)
    locations: List[str] = Field(default_factory=lambda: ["India"])
    skills: List[str] = Field(default_factory=list)
    page: int = Field(default=1, ge=1)
    per_page: int = Field(default=10, ge=1, le=50)
    enrich_emails: bool = False


class DiscoveryImportRequest(BaseModel):
    candidates: List[CandidateCreate]
    source_name: str = "Public Source"


# -------------------- AI Analysis & Scoring --------------------
class AIAnalyzeRequest(BaseModel):
    candidate_id: Optional[int] = None
    job_title: Optional[str] = None
    professional_summary: Optional[str] = None
    skills: List[str] = Field(default_factory=list)
    experience_years: Optional[float] = None
    education: Optional[str] = None
    resume_text: Optional[str] = None
    job_description: Optional[str] = None
    use_external_ai: bool = True


class AIMatchRequest(BaseModel):
    candidate_id: int
    job_id: int


class AIScoreRequest(BaseModel):
    candidate_id: int
    required_skills: List[str] = Field(default_factory=list)
    optional_skills: List[str] = Field(default_factory=list)
    target_title: str = ""
    min_experience: float = 0.0
    max_experience: float = 15.0
    preferred_cities: List[str] = Field(default_factory=list)
    job_description: str = ""


# -------------------- Jobs & Shortlist --------------------
class JobCreate(BaseModel):
    job_title: str = Field(..., min_length=2, max_length=255)
    company: str = Field(default="Nitya CloudTech", max_length=255)
    job_description: Optional[str] = None
    required_category: str = Field(default="Data Analyst")
    required_skills: List[str] = Field(default_factory=list)
    optional_skills: List[str] = Field(default_factory=list)
    min_experience: float = Field(default=0.0, ge=0.0)
    max_experience: float = Field(default=15.0, ge=0.0)
    preferred_cities: List[str] = Field(default_factory=list)
    employment_type: str = Field(default="Full-time")
    hiring_status: str = Field(default="Open")


class JobUpdate(BaseModel):
    job_title: Optional[str] = None
    company: Optional[str] = None
    job_description: Optional[str] = None
    required_category: Optional[str] = None
    required_skills: Optional[List[str]] = None
    optional_skills: Optional[List[str]] = None
    min_experience: Optional[float] = None
    max_experience: Optional[float] = None
    preferred_cities: Optional[List[str]] = None
    employment_type: Optional[str] = None
    hiring_status: Optional[str] = None


class JobOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    job_title: str
    company: str
    job_description: Optional[str] = None
    required_category: str
    required_skills: List[str] = Field(default_factory=list)
    optional_skills: List[str] = Field(default_factory=list)
    min_experience: float
    max_experience: float
    preferred_cities: List[str] = Field(default_factory=list)
    employment_type: str
    hiring_status: str
    created_at: datetime
    updated_at: datetime


class ShortlistCreate(BaseModel):
    job_id: Optional[int] = None
    status: str = Field(default="Shortlisted")
    notes: Optional[str] = None


class ShortlistUpdate(BaseModel):
    status: Optional[str] = None
    notes: Optional[str] = None


# -------------------- Verification --------------------
class EmailVerifyRequest(BaseModel):
    email: str
    candidate_id: Optional[int] = None


# -------------------- Export --------------------
class ExportRequest(BaseModel):
    candidate_ids: Optional[List[int]] = None
    category: Optional[str] = None
    min_score: Optional[float] = None
    shortlisted_only: bool = False
    spreadsheet_id: Optional[str] = None


# -------------------- Integrations & Settings --------------------
class GeminiConfigIn(BaseModel):
    api_key: str
    model: str = "gemini-1.5-flash"
    is_enabled: bool = True


class ApolloConfigIn(BaseModel):
    api_key: str
    is_enabled: bool = True


class GoogleOAuthConfigIn(BaseModel):
    client_id: str
    client_secret: str
    redirect_uri: str = "http://localhost:8000/api/integrations/google/callback"


class MatchingWeightsIn(BaseModel):
    skill_weight: float = 35.0
    title_weight: float = 25.0
    experience_weight: float = 20.0
    location_weight: float = 10.0
    project_weight: float = 10.0


class RoleSkillCreate(BaseModel):
    category: str
    item_type: str = Field(..., pattern="^(role|skill)$")
    name: str = Field(..., min_length=1, max_length=100)


class SavedSearchCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    filters: Dict[str, Any]


# -------------------- Outreach --------------------
class OutreachDraftCreate(BaseModel):
    candidate_id: int
    job_id: Optional[int] = None
    channel: str = Field(default="email", pattern="^(email|linkedin|phone)$")
    subject: str = Field(..., min_length=2, max_length=255)
    draft_message: str = Field(..., min_length=5)


class OutreachReviewIn(BaseModel):
    review_notes: Optional[str] = None
