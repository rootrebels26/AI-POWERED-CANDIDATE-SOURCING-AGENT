import json
import re
from typing import Any, Dict, List, Optional, Tuple

import httpx
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import IntegrationAccount, SystemSetting
from app.security import decrypt_dict
from app.services.catalog import (
    DATA_ANALYST_SKILLS,
    DATA_ANALYST_TITLES,
    DATA_ENGINEER_SKILLS,
    DATA_ENGINEER_TITLES,
    SKILL_ALIASES,
    get_full_catalog,
    normalize_skill,
    normalize_skills_list,
)

settings = get_settings()

DEFAULT_WEIGHTS = {
    "skill_weight": 35.0,
    "title_weight": 25.0,
    "experience_weight": 20.0,
    "location_weight": 10.0,
    "project_weight": 10.0,
}


def get_matching_weights(db: Optional[Session] = None) -> Dict[str, float]:
    if db is None:
        return dict(DEFAULT_WEIGHTS)
    setting = db.query(SystemSetting).filter(SystemSetting.key == "matching_weights").first()
    if setting and isinstance(setting.value, dict):
        merged = dict(DEFAULT_WEIGHTS)
        for k in DEFAULT_WEIGHTS:
            if k in setting.value:
                merged[k] = float(setting.value[k])
        return merged
    return dict(DEFAULT_WEIGHTS)


def extract_skills_from_text(text: str, extra_skills: Optional[List[str]] = None) -> List[str]:
    if not text:
        return []
    lowered = text.lower()
    found: List[str] = []
    seen = set()

    candidate_terms = set(SKILL_ALIASES.keys()) | {s.lower() for s in DATA_ANALYST_SKILLS + DATA_ENGINEER_SKILLS}
    if extra_skills:
        candidate_terms |= {s.lower() for s in extra_skills if s}

    for term in sorted(candidate_terms, key=len, reverse=True):
        pattern = r"(?<![a-z0-9])" + re.escape(term) + r"(?![a-z0-9])"
        if re.search(pattern, lowered):
            canonical = normalize_skill(term)
            if canonical.lower() not in seen:
                seen.add(canonical.lower())
                found.append(canonical)
    return found


def estimate_experience_years(text: str, explicit_years: Optional[float] = None) -> float:
    if explicit_years is not None and explicit_years > 0:
        return round(float(explicit_years), 1)
    if not text:
        return 0.0
    matches = re.findall(r"(\d+(?:\.\d+)?)\s*\+?\s*(?:years?|yrs?)\s*(?:of\s+)?(?:experience|exp)?", text, re.I)
    if matches:
        vals = [float(m) for m in matches if 0 <= float(m) <= 40]
        if vals:
            return round(max(vals), 1)
    return 0.0


def determine_seniority(years: float, job_title: str = "") -> str:
    title_l = (job_title or "").lower()
    if any(k in title_l for k in ["lead", "principal", "architect", "staff", "head"]):
        return "Lead"
    if "senior" in title_l or "sr." in title_l or "sr " in title_l or years >= 5.0:
        return "Senior"
    if "junior" in title_l or "jr." in title_l or "fresher" in title_l or "intern" in title_l or years < 2.0:
        return "Junior"
    return "Mid-Level"


def classify_candidate_local(
    job_title: str = "",
    skills: Optional[List[str]] = None,
    summary: str = "",
    resume_text: str = "",
    db: Optional[Session] = None,
) -> Dict[str, Any]:
    catalog = get_full_catalog(db) if db else {
        "Data Analyst": {"titles": DATA_ANALYST_TITLES, "skills": DATA_ANALYST_SKILLS},
        "Data Engineer": {"titles": DATA_ENGINEER_TITLES, "skills": DATA_ENGINEER_SKILLS},
    }

    combined_text = " ".join(filter(None, [job_title, summary, resume_text]))
    extracted = extract_skills_from_text(combined_text)
    all_skills = normalize_skills_list((skills or []) + extracted)
    skills_lower = {s.lower() for s in all_skills}
    title_l = (job_title or "").lower()

    da_score = 0.0
    de_score = 0.0

    for t in catalog["Data Analyst"]["titles"]:
        if t.lower() in title_l:
            da_score += 3.0
    for t in catalog["Data Engineer"]["titles"]:
        if t.lower() in title_l:
            de_score += 3.0

    da_skill_set = {s.lower() for s in catalog["Data Analyst"]["skills"]}
    de_skill_set = {s.lower() for s in catalog["Data Engineer"]["skills"]}

    da_overlap = len(skills_lower & da_skill_set)
    de_overlap = len(skills_lower & de_skill_set)
    da_score += da_overlap * 1.2
    de_score += de_overlap * 1.2

    # Strong differentiators
    if any(s in skills_lower for s in {"pyspark", "apache spark", "azure data factory", "azure databricks", "apache airflow", "kafka", "delta lake", "hadoop", "snowflake"}):
        de_score += 2.5
    if any(s in skills_lower for s in {"power bi", "dax", "power query", "tableau", "advanced excel"}):
        da_score += 2.5

    if da_score == 0 and de_score == 0:
        primary = "Other Technical"
        secondary = []
        confidence = 0.45
    elif de_score >= da_score:
        primary = "Data Engineer"
        secondary = ["Data Analyst"] if da_score >= 2.0 else []
        confidence = min(0.96, 0.55 + (de_score - da_score) * 0.06 + de_overlap * 0.04)
    else:
        primary = "Data Analyst"
        secondary = ["Data Engineer"] if de_score >= 2.0 else []
        confidence = min(0.96, 0.55 + (da_score - de_score) * 0.06 + da_overlap * 0.04)

    return {
        "primary_category": primary,
        "secondary_categories": secondary,
        "extracted_skills": all_skills,
        "confidence": round(confidence, 2),
        "scores": {"Data Analyst": round(da_score, 2), "Data Engineer": round(de_score, 2)},
    }


def _tfidf_similarity(text_a: str, text_b: str) -> float:
    if not text_a.strip() or not text_b.strip():
        return 0.0
    try:
        vec = TfidfVectorizer(stop_words="english", ngram_range=(1, 2))
        matrix = vec.fit_transform([text_a, text_b])
        sim = cosine_similarity(matrix[0:1], matrix[1:2])[0][0]
        return float(max(0.0, min(1.0, sim)))
    except Exception:
        return 0.0


def match_band_for_score(score: float) -> str:
    if score >= 85:
        return "Excellent Match"
    if score >= 70:
        return "Strong Match"
    if score >= 50:
        return "Potential Match"
    return "Low Match"


def score_candidate_against_job(
    candidate_title: str,
    candidate_skills: List[str],
    candidate_experience: float,
    candidate_location: str,
    candidate_preferred_location: str,
    candidate_summary: str,
    candidate_resume_text: str,
    job_title: str,
    required_skills: List[str],
    optional_skills: List[str],
    min_experience: float,
    max_experience: float,
    preferred_cities: List[str],
    job_description: str = "",
    weights: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    w = weights or dict(DEFAULT_WEIGHTS)
    total_w = sum(w.values()) or 100.0

    cand_skills_norm = normalize_skills_list(candidate_skills or [])
    cand_skills_l = {s.lower(): s for s in cand_skills_norm}

    req_norm = normalize_skills_list(required_skills or [])
    opt_norm = normalize_skills_list(optional_skills or [])

    matched_req = [s for s in req_norm if s.lower() in cand_skills_l]
    missing_req = [s for s in req_norm if s.lower() not in cand_skills_l]
    matched_opt = [s for s in opt_norm if s.lower() in cand_skills_l]

    if req_norm:
        req_ratio = len(matched_req) / len(req_norm)
        opt_bonus = (len(matched_opt) / len(opt_norm)) * 0.15 if opt_norm else 0.0
        skill_ratio = min(1.0, req_ratio * 0.9 + opt_bonus) if req_ratio < 1.0 else 1.0
    else:
        skill_ratio = 0.6 if cand_skills_norm else 0.2
    skill_score = round(skill_ratio * w["skill_weight"], 2)

    # Title relevance
    c_title_l = (candidate_title or "").lower()
    j_title_l = (job_title or "").lower()
    if j_title_l and c_title_l:
        if j_title_l in c_title_l or c_title_l in j_title_l:
            title_ratio = 1.0
        else:
            c_tokens = set(re.findall(r"[a-z0-9]+", c_title_l))
            j_tokens = set(re.findall(r"[a-z0-9]+", j_title_l))
            overlap = len(c_tokens & j_tokens)
            title_ratio = min(1.0, overlap / max(1, len(j_tokens)))
    else:
        title_ratio = 0.3
    title_score = round(title_ratio * w["title_weight"], 2)

    # Experience match
    exp = float(candidate_experience or 0.0)
    if min_experience <= exp <= max_experience:
        exp_ratio = 1.0
    elif exp < min_experience:
        gap = min_experience - exp
        exp_ratio = max(0.0, 1.0 - gap * 0.25)
    else:
        over = exp - max_experience
        exp_ratio = max(0.4, 1.0 - over * 0.1)
    experience_score = round(exp_ratio * w["experience_weight"], 2)

    # Location match
    pref_cities_l = [c.strip().lower() for c in (preferred_cities or []) if c.strip()]
    loc_text = f"{candidate_location or ''} {candidate_preferred_location or ''}".lower()
    if not pref_cities_l or "india" in pref_cities_l or "remote" in pref_cities_l:
        loc_ratio = 1.0
    elif any(city in loc_text for city in pref_cities_l):
        loc_ratio = 1.0
    elif loc_text.strip():
        loc_ratio = 0.35
    else:
        loc_ratio = 0.3
    location_score = round(loc_ratio * w["location_weight"], 2)

    # Project / domain relevance via TF-IDF
    cand_corpus = " ".join(filter(None, [candidate_title, candidate_summary, candidate_resume_text, " ".join(cand_skills_norm)]))
    job_corpus = " ".join(filter(None, [job_title, job_description, " ".join(req_norm + opt_norm)]))
    sim = _tfidf_similarity(cand_corpus, job_corpus)
    project_ratio = min(1.0, sim * 1.8) if sim > 0 else 0.3
    project_score = round(project_ratio * w["project_weight"], 2)

    raw_total = skill_score + title_score + experience_score + location_score + project_score
    total_score = round(min(100.0, max(0.0, (raw_total / total_w) * 100.0)), 1)
    band = match_band_for_score(total_score)

    explanation_parts = [
        f"Matched {len(matched_req)}/{len(req_norm)} required skills ({', '.join(matched_req) or 'None'})." if req_norm else f"Candidate has {len(cand_skills_norm)} listed skills.",
        f"Missing: {', '.join(missing_req)}." if missing_req else "No required skills missing.",
        f"Experience: {exp} yrs (target {min_experience}-{max_experience} yrs).",
        f"Title alignment: {int(title_ratio * 100)}%.",
        f"Location match: {int(loc_ratio * 100)}%.",
    ]

    return {
        "total_score": total_score,
        "match_category": band,
        "matched_skills": matched_req + [s for s in matched_opt if s not in matched_req],
        "missing_skills": missing_req,
        "experience_match": f"{exp} yrs vs {min_experience}-{max_experience} yrs ({int(exp_ratio * 100)}%)",
        "location_match": f"{int(loc_ratio * 100)}%",
        "role_match": f"{int(title_ratio * 100)}%",
        "breakdown": {
            "skill_score": skill_score,
            "title_score": title_score,
            "experience_score": experience_score,
            "location_score": location_score,
            "project_score": project_score,
        },
        "explanation": " ".join(explanation_parts),
    }


def _try_gemini_analysis(prompt: str, api_key: str, model_name: str) -> Optional[Dict[str, Any]]:
    if not api_key:
        return None
    try:
        import google.generativeai as genai

        genai.configure(api_key=api_key)
        model = genai.GenerativeModel(model_name or "gemini-1.5-flash")
        resp = model.generate_content(prompt)
        text = resp.text or ""
        match = re.search(r"\{.*\}", text, re.S)
        if match:
            return json.loads(match.group(0))
    except Exception:
        return None
    return None


def _try_ollama_analysis(prompt: str, base_url: str, model_name: str) -> Optional[Dict[str, Any]]:
    if not base_url:
        return None
    try:
        with httpx.Client(timeout=6.0) as client:
            r = client.post(
                f"{base_url.rstrip('/')}/api/generate",
                json={"model": model_name, "prompt": prompt, "stream": False},
            )
            if r.status_code == 200:
                text = r.json().get("response", "")
                match = re.search(r"\{.*\}", text, re.S)
                if match:
                    return json.loads(match.group(0))
    except Exception:
        return None
    return None


def analyze_profile(
    job_title: str = "",
    professional_summary: str = "",
    skills: Optional[List[str]] = None,
    experience_years: Optional[float] = None,
    education: str = "",
    resume_text: str = "",
    job_description: str = "",
    use_external_ai: bool = True,
    db: Optional[Session] = None,
) -> Dict[str, Any]:
    local_cls = classify_candidate_local(
        job_title=job_title,
        skills=skills,
        summary=professional_summary,
        resume_text=resume_text,
        db=db,
    )
    exp = estimate_experience_years(" ".join(filter(None, [professional_summary, resume_text])), experience_years)
    seniority = determine_seniority(exp, job_title)
    extracted_skills = local_cls["extracted_skills"]

    ai_provider = "local_fallback"
    ai_summary = (
        f"{seniority} {local_cls['primary_category']} profile"
        + (f" ({job_title})" if job_title else "")
        + (f" with {exp} years of experience" if exp else "")
        + (f" skilled in {', '.join(extracted_skills[:8])}." if extracted_skills else ".")
    )

    # Optional Gemini or Ollama enhancement
    if use_external_ai and db is not None:
        gemini_acc = db.query(IntegrationAccount).filter(IntegrationAccount.provider == "gemini").first()
        gemini_key = ""
        gemini_model = settings.GEMINI_MODEL
        if gemini_acc and gemini_acc.is_enabled and gemini_acc.encrypted_credentials:
            creds = decrypt_dict(gemini_acc.encrypted_credentials)
            gemini_key = creds.get("api_key", "")
            gemini_model = creds.get("model", gemini_model)
        elif settings.GEMINI_API_KEY:
            gemini_key = settings.GEMINI_API_KEY

        if gemini_key:
            prompt = (
                "Analyze this candidate profile strictly using ONLY the provided facts (do not invent anything). "
                "Return JSON with keys: profile_summary (string), job_suitability (string).\n"
                f"Job Title: {job_title}\nSkills: {', '.join(extracted_skills)}\n"
                f"Experience Years: {exp}\nSummary: {professional_summary[:800]}\n"
                f"Education: {education[:300]}\nJob Description: {job_description[:600]}"
            )
            gem_res = _try_gemini_analysis(prompt, gemini_key, gemini_model)
            if gem_res and gem_res.get("profile_summary"):
                ai_summary = gem_res["profile_summary"]
                ai_provider = "gemini"

    # Job suitability & missing skills if JD provided
    missing_required: List[str] = []
    job_suitability = "High" if local_cls["confidence"] >= 0.75 else "Moderate"
    matching_explanation = f"Classified as {local_cls['primary_category']} based on title and {len(extracted_skills)} technical skills."

    if job_description:
        jd_skills = extract_skills_from_text(job_description)
        cand_l = {s.lower() for s in extracted_skills}
        missing_required = [s for s in jd_skills if s.lower() not in cand_l]
        matched_cnt = len(jd_skills) - len(missing_required)
        if jd_skills:
            ratio = matched_cnt / len(jd_skills)
            job_suitability = "Excellent" if ratio >= 0.8 else ("Strong" if ratio >= 0.6 else ("Potential" if ratio >= 0.4 else "Low"))
            matching_explanation = (
                f"Matched {matched_cnt}/{len(jd_skills)} skills from job description. "
                + (f"Missing: {', '.join(missing_required)}." if missing_required else "All JD skills present.")
            )

    return {
        "primary_category": local_cls["primary_category"],
        "secondary_categories": local_cls["secondary_categories"],
        "extracted_technical_skills": extracted_skills,
        "years_of_experience": exp,
        "seniority": seniority,
        "relevant_technologies": extracted_skills[:12],
        "profile_summary": ai_summary,
        "job_suitability": job_suitability,
        "missing_required_skills": missing_required,
        "matching_explanation": matching_explanation,
        "confidence_level": local_cls["confidence"],
        "ai_provider": ai_provider,
    }
