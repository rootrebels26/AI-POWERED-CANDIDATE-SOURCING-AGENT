import io
from unittest.mock import MagicMock, patch

import openpyxl
import pandas as pd


def _register_and_login(client, email, password, full_name, role="recruiter"):
    r = client.post(
        "/api/auth/register",
        json={"email": email, "password": password, "full_name": full_name, "role": role},
    )
    assert r.status_code == 201, r.text
    return r.json()


def test_01_auth_and_permissions(client):
    # First registered user becomes admin
    admin_data = _register_and_login(client, "admin@test.com", "Secret123!", "Admin User", role="admin")
    admin_headers = {"Authorization": f"Bearer {admin_data['access_token']}"}
    assert admin_data["user"]["role"] == "admin"

    # Login works
    login_r = client.post("/api/auth/login", json={"email": "admin@test.com", "password": "Secret123!"})
    assert login_r.status_code == 200
    assert "access_token" in login_r.json()

    # Viewer role cannot create candidates (permission check)
    viewer_data = _register_and_login(client, "viewer@test.com", "Secret123!", "Viewer User", role="viewer")
    viewer_headers = {"Authorization": f"Bearer {viewer_data['access_token']}"}
    r_forbidden = client.post(
        "/api/candidates",
        json={"full_name": "Blocked Candidate"},
        headers=viewer_headers,
    )
    assert r_forbidden.status_code == 403

    # /api/auth/me works
    me_r = client.get("/api/auth/me", headers=admin_headers)
    assert me_r.status_code == 200
    assert me_r.json()["email"] == "admin@test.com"


def test_02_candidate_create_update_and_verification(client):
    login_r = client.post("/api/auth/login", json={"email": "admin@test.com", "password": "Secret123!"})
    headers = {"Authorization": f"Bearer {login_r.json()['access_token']}"}

    create_r = client.post(
        "/api/candidates",
        json={
            "full_name": "Aarav Mehta",
            "email": "aarav.mehta@example.com",
            "current_job_title": "Azure Data Engineer",
            "current_company": "Infosys",
            "experience_years": 3.5,
            "current_location": "Bengaluru",
            "preferred_location": "Pune",
            "skills": ["Python", "SQL", "PySpark", "Azure Data Factory"],
            "linkedin_url": "https://linkedin.com/in/aarav-mehta-de",
            "consent_status": "Granted",
        },
        headers=headers,
    )
    assert create_r.status_code == 201, create_r.text
    cand = create_r.json()
    assert cand["primary_category"] == "Data Engineer"
    assert cand["verification_status"] == "Unverified"

    # Update candidate
    upd_r = client.put(
        f"/api/candidates/{cand['id']}",
        json={"current_location": "Hyderabad", "experience_years": 4.0},
        headers=headers,
    )
    assert upd_r.status_code == 200
    assert upd_r.json()["current_location"] == "Hyderabad"
    assert upd_r.json()["experience_years"] == 4.0

    # Email verification check (clearly distinguishes syntax vs mailbox)
    ver_r = client.post(
        "/api/verification/email",
        json={"email": "bad-email-format", "candidate_id": cand["id"]},
        headers=headers,
    )
    assert ver_r.status_code == 200
    assert ver_r.json()["verification_status"] == "Invalid"
    assert ver_r.json()["mailbox_verified"] is False


def test_03_csv_and_xlsx_imports(client):
    login_r = client.post("/api/auth/login", json={"email": "admin@test.com", "password": "Secret123!"})
    headers = {"Authorization": f"Bearer {login_r.json()['access_token']}"}

    # CSV import
    csv_content = (
        "full_name,email,job_title,experience_years,current_location,skills\n"
        "Sneha Iyer,sneha.iyer@example.com,Data Analyst,2.5,Chennai,\"SQL, Power BI, DAX, Advanced Excel\"\n"
        "Invalid Row,not-an-email,Data Analyst,1,Delhi,SQL\n"
    ).encode("utf-8")
    r_csv = client.post(
        "/api/candidates/import",
        files={"file": ("candidates.csv", io.BytesIO(csv_content), "text/csv")},
        headers=headers,
    )
    assert r_csv.status_code == 200, r_csv.text
    assert r_csv.json()["successful"] == 1
    assert r_csv.json()["invalid"] == 1

    # XLSX import
    df = pd.DataFrame([
        {
            "full_name": "Rohan Kulkarni",
            "email": "rohan.k@example.com",
            "job_title": "PySpark Developer",
            "experience_years": 4,
            "current_location": "Pune",
            "skills": "Python, SQL, PySpark, Apache Spark",
        }
    ])
    buf = io.BytesIO()
    df.to_excel(buf, index=False)
    buf.seek(0)
    r_xlsx = client.post(
        "/api/candidates/import",
        files={"file": ("candidates.xlsx", buf, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        headers=headers,
    )
    assert r_xlsx.status_code == 200, r_xlsx.text
    assert r_xlsx.json()["successful"] == 1


def test_04_resume_extraction(client):
    login_r = client.post("/api/auth/login", json={"email": "admin@test.com", "password": "Secret123!"})
    headers = {"Authorization": f"Bearer {login_r.json()['access_token']}"}

    txt_resume = (
        b"Vikram Rao\n"
        b"vikram.rao@example.com\n"
        b"+91 9876543210\n"
        b"Senior Data Analyst with 5 years of experience in SQL, Power BI, DAX, Python, Tableau.\n"
        b"Education: B.Tech in Computer Science\n"
    )
    r = client.post(
        "/api/resumes/upload",
        files={"file": ("vikram_resume.txt", io.BytesIO(txt_resume), "text/plain")},
        headers=headers,
    )
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["extracted_data"]["email"] == "vikram.rao@example.com"
    assert "Power BI" in data["extracted_data"]["skills"]
    assert data["extracted_data"]["experience_years"] == 5.0


def test_05_ai_classification_and_matching_scores(client):
    login_r = client.post("/api/auth/login", json={"email": "admin@test.com", "password": "Secret123!"})
    headers = {"Authorization": f"Bearer {login_r.json()['access_token']}"}

    # AI classification (local fallback, no Gemini key needed)
    cls_r = client.post(
        "/api/ai/classify",
        json={"job_title": "Power BI Developer", "skills": ["SQL", "Power BI", "DAX"]},
        headers=headers,
    )
    assert cls_r.status_code == 200
    assert cls_r.json()["primary_category"] == "Data Analyst"

    # Create job requirement & run matching
    job_r = client.post(
        "/api/jobs",
        json={
            "job_title": "Azure Data Engineer",
            "required_category": "Data Engineer",
            "required_skills": ["Python", "SQL", "PySpark", "Azure Data Factory"],
            "min_experience": 1.0,
            "max_experience": 6.0,
            "preferred_cities": ["Bengaluru", "Hyderabad", "Pune"],
        },
        headers=headers,
    )
    assert job_r.status_code == 201
    job_id = job_r.json()["id"]

    match_r = client.post(f"/api/jobs/{job_id}/match", headers=headers)
    assert match_r.status_code == 200
    matches = match_r.json()["matches"]
    assert len(matches) >= 1
    assert matches[0]["total_score"] >= 70.0


def test_06_search_filters_and_deduplication(client):
    login_r = client.post("/api/auth/login", json={"email": "admin@test.com", "password": "Secret123!"})
    headers = {"Authorization": f"Bearer {login_r.json()['access_token']}"}

    # Search filter: Data Engineers with Python + SQL + PySpark
    search_r = client.get(
        "/api/candidates",
        params={"category": "Data Engineer", "include_all_skills": "Python,SQL,PySpark"},
        headers=headers,
    )
    assert search_r.status_code == 200
    assert search_r.json()["total"] >= 1

    # Duplicate rejection on exact email
    dup_r = client.post(
        "/api/candidates",
        json={"full_name": "Aarav Duplicate", "email": "aarav.mehta@example.com"},
        headers=headers,
    )
    assert dup_r.status_code == 409

    # Deduplicate scan
    scan_r = client.post("/api/candidates/deduplicate", json={"auto_merge_exact": False}, headers=headers)
    assert scan_r.status_code == 200
    assert "total_exact" in scan_r.json()


def test_07_shortlist_excel_export_and_google_sheets_mock(client):
    login_r = client.post("/api/auth/login", json={"email": "admin@test.com", "password": "Secret123!"})
    headers = {"Authorization": f"Bearer {login_r.json()['access_token']}"}

    cands = client.get("/api/candidates", headers=headers).json()["items"]
    cid = cands[0]["id"]

    # Shortlist
    sl_r = client.post(f"/api/shortlist/{cid}", json={"status": "Shortlisted", "notes": "Top profile"}, headers=headers)
    assert sl_r.status_code == 201
    assert len(client.get("/api/shortlist", headers=headers).json()) >= 1

    # Excel export (works with zero credentials)
    ex_r = client.post("/api/export/excel", json={}, headers=headers)
    assert ex_r.status_code == 200
    wb = openpyxl.load_workbook(io.BytesIO(ex_r.content))
    assert "DATA ANALYSTS" in wb.sheetnames
    assert "DATA ENGINEERS" in wb.sheetnames
    assert "SHORTLISTED CANDIDATES" in wb.sheetnames

    # Google Sheets export fails honestly when not connected
    gs_fail = client.post("/api/export/google-sheets", json={}, headers=headers)
    assert gs_fail.status_code == 400

    # Google Sheets export mocked success
    with patch("app.routers.export.export_to_google_sheets") as mock_gs:
        mock_gs.return_value = {
            "spreadsheet_id": "mock_sheet_123",
            "spreadsheet_url": "https://docs.google.com/spreadsheets/d/mock_sheet_123/edit",
            "added_per_sheet": {"DATA ANALYSTS": 1},
            "updated_per_sheet": {},
        }
        gs_ok = client.post("/api/export/google-sheets", json={}, headers=headers)
        assert gs_ok.status_code == 200
        assert gs_ok.json()["spreadsheet_id"] == "mock_sheet_123"


def test_08_missing_credentials_rate_limit_and_outreach_approval(client):
    login_r = client.post("/api/auth/login", json={"email": "admin@test.com", "password": "Secret123!"})
    headers = {"Authorization": f"Bearer {login_r.json()['access_token']}"}

    # Apollo missing credentials returns honest Not Connected
    ap_r = client.post("/api/discovery/apollo", json={"job_titles": ["Data Engineer"]}, headers=headers)
    assert ap_r.status_code == 200
    assert ap_r.json()["status"] == "Not Connected"

    # Mocked Apollo 429 rate-limit handling
    with patch("app.services.discovery.httpx.Client") as mock_client:
        mock_resp = MagicMock()
        mock_resp.status_code = 429
        mock_client.return_value.__enter__.return_value.post.return_value = mock_resp
        with patch("app.services.discovery.ApolloAdapter._get_api_key", return_value="fake-key"):
            ap_429 = client.post("/api/discovery/apollo", json={"job_titles": ["Data Engineer"]}, headers=headers)
            assert ap_429.status_code == 200
            assert ap_429.json()["status"] == "Quota Exhausted"

    # Outreach approval workflow (never auto-contacts)
    cands = client.get("/api/candidates", headers=headers).json()["items"]
    consented_cand = next((c for c in cands if c["consent_status"] == "Granted"), None)
    assert consented_cand is not None

    draft_r = client.post(
        "/api/outreach/draft",
        json={
            "candidate_id": consented_cand["id"],
            "channel": "email",
            "subject": "Azure Data Engineer Role",
            "draft_message": "Hi, we would love to discuss an opportunity at Nitya CloudTech.",
        },
        headers=headers,
    )
    assert draft_r.status_code == 201
    approval_id = draft_r.json()["id"]
    assert draft_r.json()["status"] == "Pending Approval"

    app_r = client.post(f"/api/outreach/{approval_id}/approve", json={"review_notes": "Approved"}, headers=headers)
    assert app_r.status_code == 200
    assert app_r.json()["status"] == "Approved"
