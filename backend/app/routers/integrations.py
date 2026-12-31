from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models import IntegrationAccount, User
from app.schemas import ApolloConfigIn, GeminiConfigIn, GoogleOAuthConfigIn
from app.security import (
    decrypt_dict,
    encrypt_dict,
    get_current_user,
    mask_secret,
    record_audit_log,
    require_admin,
)
from app.services.discovery import ApolloAdapter
from app.services.google_sheets import generate_google_auth_url, handle_google_callback

router = APIRouter(tags=["Integrations"])
settings = get_settings()

PROVIDERS = ["gemini", "apollo", "google_oauth", "ollama"]


def _format_integration(provider: str, acc: IntegrationAccount | None) -> dict:
    if not acc:
        env_configured = False
        if provider == "gemini" and settings.GEMINI_API_KEY:
            env_configured = True
        elif provider == "apollo" and settings.APOLLO_API_KEY:
            env_configured = True
        elif provider == "google_oauth" and settings.GOOGLE_CLIENT_ID and settings.GOOGLE_CLIENT_SECRET:
            env_configured = True
        elif provider == "ollama" and settings.OLLAMA_BASE_URL:
            env_configured = True

        return {
            "provider": provider,
            "is_enabled": False,
            "status": "Not Connected",
            "has_credentials": env_configured,
            "masked_secret": "",
            "config_metadata": {},
            "credits_remaining": None,
            "last_tested_at": None,
            "last_error": None,
        }

    creds = decrypt_dict(acc.encrypted_credentials)
    secret_val = creds.get("api_key") or creds.get("client_secret") or creds.get("token") or ""
    return {
        "provider": provider,
        "is_enabled": acc.is_enabled,
        "status": acc.status if acc.is_enabled else "Integration Disabled",
        "has_credentials": bool(creds),
        "masked_secret": mask_secret(secret_val),
        "config_metadata": acc.config_metadata or {},
        "credits_remaining": acc.credits_remaining,
        "last_tested_at": acc.last_tested_at,
        "last_error": acc.last_error,
    }


@router.get("/api/integrations")
def list_integrations(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    accounts = {a.provider: a for a in db.query(IntegrationAccount).all()}
    return [_format_integration(p, accounts.get(p)) for p in PROVIDERS]


@router.post("/api/integrations/gemini/connect")
def connect_gemini(
    payload: GeminiConfigIn,
    request: Request,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    acc = db.query(IntegrationAccount).filter(IntegrationAccount.provider == "gemini").first()
    if not acc:
        acc = IntegrationAccount(provider="gemini")
        db.add(acc)

    acc.encrypted_credentials = encrypt_dict({"api_key": payload.api_key.strip(), "model": payload.model})
    acc.is_enabled = payload.is_enabled
    acc.status = "Connected" if payload.api_key.strip() and payload.is_enabled else "Integration Disabled"
    acc.config_metadata = {"model": payload.model}
    acc.last_error = None
    db.commit()
    record_audit_log(db, "integration_configured", "integration", "gemini", user_id=current_user.id, request=request)
    return _format_integration("gemini", acc)


@router.post("/api/integrations/apollo/connect")
def connect_apollo(
    payload: ApolloConfigIn,
    request: Request,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    acc = db.query(IntegrationAccount).filter(IntegrationAccount.provider == "apollo").first()
    if not acc:
        acc = IntegrationAccount(provider="apollo")
        db.add(acc)

    acc.encrypted_credentials = encrypt_dict({"api_key": payload.api_key.strip()})
    acc.is_enabled = payload.is_enabled
    acc.status = "Connected" if payload.api_key.strip() and payload.is_enabled else "Integration Disabled"
    acc.last_error = None
    db.commit()
    record_audit_log(db, "integration_configured", "integration", "apollo", user_id=current_user.id, request=request)
    return _format_integration("apollo", acc)


@router.post("/api/integrations/google/config")
def save_google_oauth_config(
    payload: GoogleOAuthConfigIn,
    request: Request,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    acc = db.query(IntegrationAccount).filter(IntegrationAccount.provider == "google_oauth").first()
    if not acc:
        acc = IntegrationAccount(provider="google_oauth")
        db.add(acc)

    existing = decrypt_dict(acc.encrypted_credentials) if acc.encrypted_credentials else {}
    existing.update({
        "client_id": payload.client_id.strip(),
        "client_secret": payload.client_secret.strip(),
        "redirect_uri": payload.redirect_uri.strip(),
    })
    acc.encrypted_credentials = encrypt_dict(existing)
    acc.config_metadata = {"client_id": payload.client_id.strip(), "redirect_uri": payload.redirect_uri.strip()}
    acc.status = "Connected" if existing.get("token") else "Not Connected"
    db.commit()
    record_audit_log(db, "integration_configured", "integration", "google_oauth", user_id=current_user.id, request=request)
    return _format_integration("google_oauth", acc)


@router.post("/api/integrations/google/connect")
def connect_google_oauth(
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    try:
        auth_url = generate_google_auth_url(db)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return {"auth_url": auth_url}


@router.get("/api/integrations/google/callback")
def google_oauth_callback(
    code: str = Query(...),
    db: Session = Depends(get_db),
):
    try:
        handle_google_callback(db, code)
        return RedirectResponse(url=f"{settings.FRONTEND_URL}/integrations?google=connected")
    except Exception as exc:
        return RedirectResponse(url=f"{settings.FRONTEND_URL}/integrations?google=error&detail={str(exc)}")


@router.post("/api/integrations/{provider}/test")
def test_integration(
    provider: str,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    acc = db.query(IntegrationAccount).filter(IntegrationAccount.provider == provider).first()
    if not acc or not acc.encrypted_credentials:
        if provider == "ollama":
            import httpx
            try:
                r = httpx.get(f"{settings.OLLAMA_BASE_URL.rstrip('/')}/api/tags", timeout=3.0)
                if r.status_code == 200:
                    return {"provider": "ollama", "status": "Connected", "ok": True, "detail": "Local Ollama is running."}
            except Exception:
                pass
            return {"provider": "ollama", "status": "Not Connected", "ok": False, "detail": "Local Ollama server not reachable."}
        return {"provider": provider, "status": "Not Connected", "ok": False, "detail": "No credentials configured."}

    creds = decrypt_dict(acc.encrypted_credentials)
    acc.last_tested_at = datetime.now(timezone.utc)

    if provider == "apollo":
        res = ApolloAdapter().test_connection(creds.get("api_key", ""))
        acc.status = res["status"]
        acc.last_error = None if res["ok"] else res["detail"]
        db.commit()
        return {"provider": provider, **res}

    if provider == "gemini":
        api_key = creds.get("api_key", "")
        if not api_key:
            acc.status = "Not Connected"
            db.commit()
            return {"provider": provider, "status": "Not Connected", "ok": False, "detail": "Gemini API key missing."}
        try:
            import google.generativeai as genai
            genai.configure(api_key=api_key)
            list(genai.list_models())
            acc.status = "Connected"
            acc.last_error = None
            db.commit()
            return {"provider": provider, "status": "Connected", "ok": True, "detail": "Gemini API key is valid."}
        except Exception as exc:
            err = str(exc)
            status_val = "Quota Exhausted" if "quota" in err.lower() or "429" in err else "Authentication Failed"
            acc.status = status_val
            acc.last_error = err
            db.commit()
            return {"provider": provider, "status": status_val, "ok": False, "detail": err}

    if provider == "google_oauth":
        has_token = bool(creds.get("token"))
        status_val = "Connected" if has_token else "Not Connected"
        acc.status = status_val
        db.commit()
        return {
            "provider": provider,
            "status": status_val,
            "ok": has_token,
            "detail": "Google OAuth token active." if has_token else "Client configured, awaiting OAuth sign-in.",
        }

    raise HTTPException(status_code=404, detail="Unknown integration provider")


@router.delete("/api/integrations/{provider}")
def disconnect_integration(
    provider: str,
    request: Request,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    acc = db.query(IntegrationAccount).filter(IntegrationAccount.provider == provider).first()
    if acc:
        db.delete(acc)
        db.commit()
    record_audit_log(db, "integration_disconnected", "integration", provider, user_id=current_user.id, request=request)
    return {"disconnected": True, "provider": provider}
