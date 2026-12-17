# Cloud Deployment & Cross-Platform Verification Guide

## 1. Architecture Summary
The **Smart Resume Screening System** runs as a centralized FastAPI web application serving:
- **Responsive Cross-Platform Frontend (`/`, `/static/*`):** Mobile-first HTML5/CSS3/ES6 UI tested for desktop, laptop, tablet/iPad, Android, and iPhone viewports across Chrome, Edge, Firefox, Safari, and Opera.
- **Authenticated REST API (`/api/*`):** PBKDF2-HMAC-SHA256 user authentication, HTTP-only session cookies + Bearer tokens, GZip compression, security headers, and SQLite WAL multi-user workspace isolation (`backend/db.py`).
- **Pre-loaded ML Engine:** Logistic Regression classifier trained once on startup and shared safely across concurrent users.

---

## 2. Cloud Hosting Options (Zero Python Setup for End Users)

### Option A: Deploy to Render (Recommended — Free HTTPS URL)
1. Push this repository to a GitHub account.
2. Sign in to [Render](https://render.com) and click **New → Blueprint** (or **New → Web Service**).
3. Select the repository; Render automatically detects `render.yaml` and `Dockerfile`.
4. Once built, Render assigns a public HTTPS URL (e.g., `https://smart-resume-screening-system.onrender.com`) accessible from any Windows, macOS, Linux, Android, or iOS browser.

### Option B: Deploy via Docker (Any Cloud VM / Railway / Fly.io / AWS / GCP)
```bash
docker build -t smart-resume-screening .
docker run -d -p 8000:8000 -e SRSS_COOKIE_SECURE=false smart-resume-screening
```
Health check endpoint: `GET /api/health`

### Option C: Local Multi-Device LAN Access (Windows / macOS / Linux)
Run the server on host `0.0.0.0`:
```powershell
.\.venv\Scripts\uvicorn.exe backend.app:app --host 0.0.0.0 --port 8000
```
Then open `http://<your-machine-ip>:8000` from any smartphone, tablet, or laptop on the same Wi-Fi network.

---

## 3. Environment Variables

| Variable | Default | Description |
|---|---|---|
| `PORT` | `8000` | HTTP port bound by Uvicorn |
| `SRSS_DB_PATH` | `data/app_state.db` | SQLite database file path |
| `SRSS_COOKIE_SECURE` | `false` | Set `"true"` behind HTTPS in cloud production |
| `SRSS_ALLOWED_ORIGINS` | `*` | Comma-separated CORS origins |
| `SRSS_SESSION_TTL_HOURS` | `24` | Session cookie expiration in hours |
| `SRSS_DEMO_EMAIL` | `recruiter@smartscreen.ai` | Seeded demo recruiter email |
| `SRSS_DEMO_PASSWORD` | `Recruiter@2026` | Seeded demo recruiter password |
