# Nitya CloudTech — Free AI-Powered Candidate Sourcing Agent

A complete, zero-cost-first full-stack Recruitment Intelligence Platform for discovering, analysing, deduplicating, matching, shortlisting, and exporting **Data Analyst** and **Data Engineer** candidates across India.

## Key Features

- **Zero-Cost Core Operation**: Runs completely without paid APIs (Gemini, Apollo, or Hunter). Uses a local Python + Regex + Skill Dictionary + TF-IDF (`scikit-learn`) AI engine.
- **Target Categories**: Pre-configured for **Category A (Data Analyst)** and **Category B (Data Engineer)** with customizable roles and skills in Settings.
- **5-Source Candidate Discovery**:
  1. Manual Entry & Profile URLs
  2. Configurable Authorised Public Source Adapter (GitHub Public Users API; zero LinkedIn scraping)
  3. Optional Apollo.io Connector (with rate-limit & credit handling)
  4. Public Candidate Application Form (`/apply`)
  5. Recruiter CSV / XLSX Bulk Import with row-level validation & duplicate summary
- **AI Profile Analysis & Configurable Matching (0–100)**:
  - Default weights: Skill Match (35), Job Title Relevance (25), Experience (20), Location (10), Project/Domain (10).
  - Bands: Excellent (85–100), Strong (70–84), Potential (50–69), Low (<50).
  - Optional Gemini Free Tier & Local Ollama support with automatic local fallback.
- **Resume Processing**: Private storage & text extraction for PDF (`PyMuPDF`), DOCX (`python-docx`), and TXT. Never exposed via public URLs.
- **Deduplication Engine**: Exact match on normalized email, profile URL, or source ID; fuzzy suggestions on name/company/phone; manual merge preserving all source references.
- **Contact Verification**: Clearly distinguishes email syntax validation from actual mailbox verification.
- **Human-Controlled Outreach Approval**: No automatic candidate messaging. Drafts require explicit Admin approval and respect consent & suppression lists.
- **Exports**:
  - **Excel (.xlsx)** via `openpyxl` (7 worksheets: `DATA ANALYSTS`, `DATA ENGINEERS`, `POWER BI DEVELOPERS`, `SQL DEVELOPERS`, `AZURE DATA ENGINEERS`, `PYSPARK DEVELOPERS`, `SHORTLISTED CANDIDATES`).
  - **CSV** export.
  - **Google Sheets Export** via Google OAuth 2.0 (`NITYA CLOUDTECH — CANDIDATE DATABASE`).

---

## Architecture

- **Backend**: Python 3.11+, FastAPI, SQLAlchemy 2.0, Alembic, Pydantic v2, scikit-learn, pandas, openpyxl, PyMuPDF, python-docx.
- **Database**: MySQL 8.0 (production) / SQLite (zero-setup local development).
- **Frontend**: Vue 3, Vite, Pinia, Vue Router, Axios, Bootstrap 5, Chart.js.

---

## Local Installation & Setup

### 1. Environment Configuration
```bash
cp .env.example .env
```
Update `SECRET_KEY` and `ENCRYPTION_KEY` for production. By default, `.env.example` uses SQLite (`sqlite:///./nitya_sourcing.db`) so it runs immediately without external DB setup.

### 2. Backend Setup
```bash
cd backend
python -m venv .venv
# Windows:
.venv\Scripts\activate
# Linux/macOS:
# source .venv/bin/activate

pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```
- API Docs (Swagger): `http://localhost:8000/docs`
- Default Admin (seeded on first startup): `admin@nityacloudtech.com` / `Admin@Nitya2025!`

### 3. Frontend Setup
```bash
cd frontend
npm install
npm run dev
```
- Frontend URL: `http://localhost:5173`
- Public Candidate Application Form: `http://localhost:5173/apply`

### 4. Running Automated Tests
```bash
cd backend
.venv\Scripts\pytest -v
```

---

## Optional External Integrations Setup

1. **Google OAuth 2.0 (for Google Sheets Export)**:
   - Create a project in Google Cloud Console and enable **Google Sheets API** and **Google Drive API**.
   - Create OAuth 2.0 Web Client credentials with Redirect URI: `http://localhost:8000/api/integrations/google/callback` (or your production HTTPS domain).
   - Enter Client ID and Client Secret in **Integrations** → **Save Config** → **Connect Google**.
2. **Gemini Free Tier (Optional)**:
   - Obtain a free API key from Google AI Studio and save it in **Integrations**.
3. **Apollo.io (Optional)**:
   - Enter your Apollo API key in **Integrations**. Note that Apollo free accounts have credit/endpoint limits.

---

## Production Deployment (Linux VPS + Nginx + MySQL + SSL)

1. Provision Ubuntu 22.04/24.04 VPS with Python 3.11+, Node 20+, MySQL 8.0, and Nginx.
2. Create MySQL database & user:
   ```sql
   CREATE DATABASE nitya_sourcing CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
   CREATE USER 'nitya_user'@'localhost' IDENTIFIED BY 'strong_password';
   GRANT ALL PRIVILEGES ON nitya_sourcing.* TO 'nitya_user'@'localhost';
   FLUSH PRIVILEGES;
   ```
3. Set `DATABASE_URL=mysql+pymysql://nitya_user:strong_password@localhost:3306/nitya_sourcing?charset=utf8mb4` in `.env` and run `alembic upgrade head`.
4. Build frontend: `cd frontend && npm ci && npm run build`.
5. Copy `deploy/nitya-sourcing.service` to `/etc/systemd/system/` and enable:
   ```bash
   sudo systemctl daemon-reload
   sudo systemctl enable --now nitya-sourcing
   ```
6. Copy `deploy/nginx.conf` to `/etc/nginx/sites-available/nitya-sourcing`, symlink to `sites-enabled`, and run Certbot for Let's Encrypt SSL:
   ```bash
   sudo certbot --nginx -d sourcing.nityacloudtech.com
   ```

---

## Troubleshooting

- **Missing API Keys**: The platform intentionally runs without Gemini, Apollo, or Google OAuth. Integrations show `Not Connected`, and local AI + Excel/CSV export continue working normally.
- **Google OAuth `redirect_uri_mismatch`**: Ensure the Redirect URI in Google Cloud Console matches `GOOGLE_REDIRECT_URI` in `.env` and Integrations settings exactly.
- **Resume Upload Fails**: Only `.pdf`, `.docx`, and `.txt` files up to `MAX_RESUME_SIZE_MB` (default 10 MB) are accepted.
- **MySQL Connection Errors**: Verify `pymysql` is installed and `DATABASE_URL` uses `mysql+pymysql://...`.
