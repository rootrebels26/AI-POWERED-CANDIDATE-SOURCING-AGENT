import re
import uuid
from pathlib import Path
from typing import Any, Dict, List

import fitz  # PyMuPDF
from docx import Document

from app.config import get_settings
from app.services.ai_engine import estimate_experience_years, extract_skills_from_text

settings = get_settings()

ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt"}


def extract_text_from_file(file_path: Path, ext: str) -> str:
    ext = ext.lower()
    if ext == ".txt":
        return file_path.read_text(encoding="utf-8", errors="ignore")
    if ext == ".pdf":
        parts: List[str] = []
        with fitz.open(str(file_path)) as doc:
            for page in doc:
                parts.append(page.get_text("text"))
        return "\n".join(parts)
    if ext == ".docx":
        doc = Document(str(file_path))
        lines = [p.text for p in doc.paragraphs if p.text.strip()]
        for table in doc.tables:
            for row in table.rows:
                row_text = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
                if row_text:
                    lines.append(row_text)
        return "\n".join(lines)
    raise ValueError(f"Unsupported resume format: {ext}")


def parse_resume_text(text: str) -> Dict[str, Any]:
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]

    # Email
    email_match = re.search(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}", text)
    email = email_match.group(0) if email_match else None

    # Phone (Indian & international patterns)
    phone_match = re.search(r"(?:\+?91[\s\-]?)?[6-9]\d{9}|\+?\d[\d\s\-]{8,14}\d", text)
    phone = phone_match.group(0).strip() if phone_match else None

    # LinkedIn URL
    linkedin_match = re.search(r"https?://(?:www\.)?linkedin\.com/in/[A-Za-z0-9\-_%]+/?", text, re.I)
    linkedin_url = linkedin_match.group(0) if linkedin_match else None

    # Heuristic name from top lines
    name = None
    for ln in lines[:5]:
        if email and email in ln:
            continue
        if phone and phone in ln:
            continue
        if any(w in ln.lower() for w in ["resume", "curriculum vitae", "cv", "profile", "summary", "email", "phone"]):
            continue
        if 2 <= len(ln.split()) <= 4 and re.match(r"^[A-Za-z.\s]+$", ln):
            name = ln
            break

    skills = extract_skills_from_text(text)
    experience_years = estimate_experience_years(text)

    # Extract section snippets
    education_lines: List[str] = []
    project_lines: List[str] = []
    cert_lines: List[str] = []
    employment_lines: List[str] = []

    current_section = ""
    for ln in lines:
        low = ln.lower()
        if any(k in low for k in ["education", "academic", "qualification", "b.tech", "b.e", "m.tech", "bca", "mca", "b.sc"]):
            current_section = "education"
            if len(ln) > 15:
                education_lines.append(ln)
            continue
        if any(k in low for k in ["project", "projects"]):
            current_section = "projects"
            continue
        if any(k in low for k in ["certification", "certifications", "licenses"]):
            current_section = "certifications"
            continue
        if any(k in low for k in ["experience", "employment", "work history"]):
            current_section = "experience"
            continue

        if current_section == "education" and len(education_lines) < 5:
            education_lines.append(ln)
        elif current_section == "projects" and len(project_lines) < 6:
            project_lines.append(ln)
        elif current_section == "certifications" and len(cert_lines) < 5:
            cert_lines.append(ln)
        elif current_section == "experience" and len(employment_lines) < 8:
            employment_lines.append(ln)

    return {
        "name": name,
        "email": email,
        "phone": phone,
        "linkedin_url": linkedin_url,
        "skills": skills,
        "experience_years": experience_years,
        "employment_history": employment_lines,
        "education": education_lines,
        "projects": project_lines,
        "certifications": cert_lines,
    }


def save_private_resume(file_bytes: bytes, original_filename: str) -> Dict[str, Any]:
    ext = Path(original_filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise ValueError(f"Unsupported file type '{ext}'. Allowed: PDF, DOCX, TXT")

    max_bytes = settings.MAX_RESUME_SIZE_MB * 1024 * 1024
    if len(file_bytes) > max_bytes:
        raise ValueError(f"File exceeds maximum size of {settings.MAX_RESUME_SIZE_MB} MB")

    safe_name = f"{uuid.uuid4().hex}{ext}"
    dest = settings.upload_path / safe_name
    dest.write_bytes(file_bytes)

    text = extract_text_from_file(dest, ext)
    extracted = parse_resume_text(text)

    return {
        "stored_path": str(dest),
        "file_type": ext.lstrip("."),
        "file_size_bytes": len(file_bytes),
        "extracted_text": text,
        "extracted_data": extracted,
    }
