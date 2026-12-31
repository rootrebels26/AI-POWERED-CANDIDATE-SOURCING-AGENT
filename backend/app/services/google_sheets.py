import time
from typing import Any, Dict, List, Optional

from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import Flow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import Candidate, IntegrationAccount, Shortlist
from app.security import decrypt_dict, encrypt_dict
from app.services.exporter import EXPORT_HEADERS, WORKSHEET_NAMES, _bucket_candidates, candidate_to_row

settings = get_settings()

GOOGLE_SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive.file",
]

SPREADSHEET_TITLE = "NITYA CLOUDTECH — CANDIDATE DATABASE"


def get_google_oauth_config(db: Session) -> Dict[str, str]:
    acc = db.query(IntegrationAccount).filter(IntegrationAccount.provider == "google_oauth").first()
    creds = decrypt_dict(acc.encrypted_credentials) if acc and acc.encrypted_credentials else {}
    return {
        "client_id": creds.get("client_id") or settings.GOOGLE_CLIENT_ID,
        "client_secret": creds.get("client_secret") or settings.GOOGLE_CLIENT_SECRET,
        "redirect_uri": creds.get("redirect_uri") or settings.GOOGLE_REDIRECT_URI,
    }


def _build_flow(cfg: Dict[str, str]) -> Flow:
    client_config = {
        "web": {
            "client_id": cfg["client_id"],
            "client_secret": cfg["client_secret"],
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
            "redirect_uris": [cfg["redirect_uri"]],
        }
    }
    return Flow.from_client_config(client_config, scopes=GOOGLE_SCOPES, redirect_uri=cfg["redirect_uri"])


def generate_google_auth_url(db: Session) -> str:
    cfg = get_google_oauth_config(db)
    if not cfg["client_id"] or not cfg["client_secret"]:
        raise ValueError("Google OAuth Client ID and Client Secret are not configured.")
    flow = _build_flow(cfg)
    auth_url, _ = flow.authorization_url(access_type="offline", include_granted_scopes="true", prompt="consent")
    return auth_url


def handle_google_callback(db: Session, code: str) -> Dict[str, Any]:
    cfg = get_google_oauth_config(db)
    if not cfg["client_id"] or not cfg["client_secret"]:
        raise ValueError("Google OAuth Client ID and Client Secret are not configured.")

    flow = _build_flow(cfg)
    flow.fetch_token(code=code)
    credentials = flow.credentials

    acc = db.query(IntegrationAccount).filter(IntegrationAccount.provider == "google_oauth").first()
    if not acc:
        acc = IntegrationAccount(provider="google_oauth")
        db.add(acc)

    existing = decrypt_dict(acc.encrypted_credentials) if acc.encrypted_credentials else {}
    existing.update({
        "client_id": cfg["client_id"],
        "client_secret": cfg["client_secret"],
        "redirect_uri": cfg["redirect_uri"],
        "token": credentials.token,
        "refresh_token": credentials.refresh_token or existing.get("refresh_token"),
        "token_uri": credentials.token_uri,
        "scopes": list(credentials.scopes or GOOGLE_SCOPES),
    })
    acc.encrypted_credentials = encrypt_dict(existing)
    acc.is_enabled = True
    acc.status = "Connected"
    acc.last_error = None
    db.commit()
    return {"status": "Connected"}


def _execute_with_retry(request_fn, retries: int = 3):
    delay = 1.0
    for attempt in range(retries):
        try:
            return request_fn().execute()
        except HttpError as exc:
            status_code = exc.resp.status if exc.resp else 500
            if status_code in (429, 500, 502, 503) and attempt < retries - 1:
                time.sleep(delay)
                delay *= 2
                continue
            raise


def export_to_google_sheets(
    db: Session,
    candidates: List[Candidate],
    spreadsheet_id: Optional[str] = None,
) -> Dict[str, Any]:
    acc = db.query(IntegrationAccount).filter(IntegrationAccount.provider == "google_oauth").first()
    if not acc or not acc.is_enabled or not acc.encrypted_credentials:
        raise ValueError("Google account is not connected. Connect Google OAuth 2.0 in Integrations first.")

    creds_data = decrypt_dict(acc.encrypted_credentials)
    if not creds_data.get("token"):
        raise ValueError("Google OAuth access token missing. Please reconnect your Google account.")

    credentials = Credentials(
        token=creds_data.get("token"),
        refresh_token=creds_data.get("refresh_token"),
        token_uri=creds_data.get("token_uri", "https://oauth2.googleapis.com/token"),
        client_id=creds_data.get("client_id"),
        client_secret=creds_data.get("client_secret"),
        scopes=creds_data.get("scopes", GOOGLE_SCOPES),
    )

    service = build("sheets", "v4", credentials=credentials)
    sheets_api = service.spreadsheets()

    target_spreadsheet_id = spreadsheet_id or (acc.config_metadata or {}).get("spreadsheet_id")
    if not target_spreadsheet_id:
        body = {
            "properties": {"title": SPREADSHEET_TITLE},
            "sheets": [{"properties": {"title": name}} for name in WORKSHEET_NAMES],
        }
        created = _execute_with_retry(lambda: sheets_api.create(body=body))
        target_spreadsheet_id = created["spreadsheetId"]
        meta = dict(acc.config_metadata or {})
        meta["spreadsheet_id"] = target_spreadsheet_id
        acc.config_metadata = meta
        db.commit()

    shortlisted_ids = {s.candidate_id for s in db.query(Shortlist.candidate_id).all()}
    buckets = _bucket_candidates(candidates, shortlisted_ids)

    exported_counts: Dict[str, int] = {}
    updated_counts: Dict[str, int] = {}

    # Ensure all worksheets exist
    spreadsheet_meta = _execute_with_retry(lambda: sheets_api.get(spreadsheetId=target_spreadsheet_id))
    existing_sheets = {s["properties"]["title"] for s in spreadsheet_meta.get("sheets", [])}
    missing_sheets = [name for name in WORKSHEET_NAMES if name not in existing_sheets]
    if missing_sheets:
        requests = [{"addSheet": {"properties": {"title": name}}} for name in missing_sheets]
        _execute_with_retry(lambda: sheets_api.batchUpdate(spreadsheetId=target_spreadsheet_id, body={"requests": requests}))

    for sheet_name in WORKSHEET_NAMES:
        range_str = f"'{sheet_name}'!A1:Q"
        existing_resp = _execute_with_retry(lambda r=range_str: sheets_api.values().get(spreadsheetId=target_spreadsheet_id, range=r))
        existing_values = existing_resp.get("values", [])

        if not existing_values:
            existing_values = [EXPORT_HEADERS]

        # Map Candidate ID (column A) -> row index (0-based in existing_values)
        id_to_row_idx: Dict[str, int] = {}
        for idx, row in enumerate(existing_values[1:], start=1):
            if row and str(row[0]).strip():
                id_to_row_idx[str(row[0]).strip()] = idx

        added = 0
        updated = 0
        for cand in buckets[sheet_name]:
            row_vals = [str(v) if v is not None else "" for v in candidate_to_row(cand)]
            cid_str = str(cand.id)
            if cid_str in id_to_row_idx:
                existing_values[id_to_row_idx[cid_str]] = row_vals
                updated += 1
            else:
                id_to_row_idx[cid_str] = len(existing_values)
                existing_values.append(row_vals)
                added += 1

        _execute_with_retry(
            lambda r=f"'{sheet_name}'!A1", vals=existing_values: sheets_api.values().update(
                spreadsheetId=target_spreadsheet_id,
                range=r,
                valueInputOption="USER_ENTERED",
                body={"values": vals},
            )
        )
        exported_counts[sheet_name] = added
        updated_counts[sheet_name] = updated

    return {
        "spreadsheet_id": target_spreadsheet_id,
        "spreadsheet_url": f"https://docs.google.com/spreadsheets/d/{target_spreadsheet_id}/edit",
        "added_per_sheet": exported_counts,
        "updated_per_sheet": updated_counts,
    }
