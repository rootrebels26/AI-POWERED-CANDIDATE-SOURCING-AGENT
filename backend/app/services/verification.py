import re
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from email_validator import EmailNotValidError, validate_email
from sqlalchemy.orm import Session

from app.models import Candidate, CandidateVerification

DISPOSABLE_DOMAINS = {
    "mailinator.com",
    "tempmail.com",
    "10minutemail.com",
    "guerrillamail.com",
    "yopmail.com",
    "throwawaymail.com",
}


def verify_email_address(
    email: Optional[str],
    db: Optional[Session] = None,
    candidate_id: Optional[int] = None,
    source_attribution: str = "Local Syntax Check",
) -> Dict[str, Any]:
    if not email or not email.strip():
        result = {
            "email": None,
            "syntax_valid": False,
            "mailbox_verified": False,
            "verification_status": "Not Available",
            "provider": "local_syntax",
            "source_attribution": source_attribution,
            "verified_at": datetime.now(timezone.utc),
            "details": {"note": "No email address provided."},
        }
    else:
        cleaned = email.strip()
        syntax_valid = False
        normalized = cleaned
        domain = ""
        error_msg = ""

        try:
            v = validate_email(cleaned, check_deliverability=False)
            syntax_valid = True
            normalized = v.normalized
            domain = v.domain.lower()
        except EmailNotValidError as exc:
            error_msg = str(exc)

        if not syntax_valid:
            status = "Invalid"
            note = f"Email syntax invalid: {error_msg}"
        elif domain in DISPOSABLE_DOMAINS:
            status = "Risky"
            note = f"Disposable domain detected ({domain}). Syntax valid; mailbox not verified."
        elif re.search(r"^(noreply|no-reply|donotreply|test|admin)@", normalized, re.I):
            status = "Risky"
            note = "Role-based or non-personal address. Syntax valid; mailbox not verified."
        else:
            # Clearly distinguish syntax validation from actual mailbox verification
            status = "Unverified"
            note = "Syntax is valid. Actual mailbox delivery was not probed (no paid verification provider configured)."

        result = {
            "email": normalized,
            "syntax_valid": syntax_valid,
            "mailbox_verified": False,
            "verification_status": status,
            "provider": "local_syntax",
            "source_attribution": source_attribution,
            "verified_at": datetime.now(timezone.utc),
            "details": {"note": note, "domain": domain},
        }

    if db is not None and candidate_id is not None:
        cand = db.query(Candidate).filter(Candidate.id == candidate_id).first()
        if cand:
            cand.verification_status = result["verification_status"]
            rec = CandidateVerification(
                candidate_id=cand.id,
                email=result["email"],
                syntax_valid=result["syntax_valid"],
                mailbox_verified=result["mailbox_verified"],
                verification_status=result["verification_status"],
                provider=result["provider"],
                source_attribution=result["source_attribution"],
                details=result["details"],
            )
            db.add(rec)
            db.commit()

    return result
