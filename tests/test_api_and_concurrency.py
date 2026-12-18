"""Tests for FastAPI REST API, Authentication, Security Headers, Charts, and Multi-User Concurrency."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from fastapi.testclient import TestClient

from backend.app import create_app


def test_health_frontend_and_security_headers(tmp_path: Path) -> None:
    app = create_app(db_path=tmp_path / "test.db")
    with TestClient(app) as client:
        health = client.get("/api/health")
        assert health.status_code == 200
        assert health.json()["status"] == "ok"
        assert health.headers["x-content-type-options"] == "nosniff"
        assert health.headers["x-frame-options"] == "DENY"

        index = client.get("/")
        assert index.status_code == 200
        assert "viewport" in index.text
        assert "Smart Resume Screening System" in index.text

        # React Router SPA fallback routes should serve index.html
        spa_route = client.get("/ranking")
        assert spa_route.status_code == 200
        assert '<div id="root"></div>' in spa_route.text

        # Built Vite CSS/JS assets should be served under /assets/
        dist_assets = list((Path(__file__).resolve().parent.parent / "frontend" / "dist" / "assets").glob("*"))
        assert len(dist_assets) >= 2
        for asset in dist_assets:
            resp = client.get(f"/assets/{asset.name}")
            assert resp.status_code == 200


def test_auth_registration_login_logout_and_unauthorized_guard(tmp_path: Path) -> None:
    app = create_app(db_path=tmp_path / "test_auth.db")
    with TestClient(app) as client:
        # Unauthenticated calls must fail with 401
        assert client.get("/api/resumes").status_code == 401

        reg = client.post(
            "/api/auth/register",
            json={
                "full_name": "Test Recruiter",
                "username": "recruiter1",
                "email": "recruiter1@example.com",
                "password": "StrongPassword123!",
            },
        )
        assert reg.status_code == 200
        assert reg.json()["user"]["username"] == "recruiter1"

        me = client.get("/api/auth/me")
        assert me.status_code == 200
        assert me.json()["user"]["email"] == "recruiter1@example.com"

        client.post("/api/auth/logout")
        assert client.get("/api/auth/me").status_code == 401

        bad_login = client.post(
            "/api/auth/login",
            json={"email_or_username": "recruiter1", "password": "WrongPassword"},
        )
        assert bad_login.status_code == 401

        good_login = client.post(
            "/api/auth/login",
            json={"email_or_username": "recruiter1@example.com", "password": "StrongPassword123!"},
        )
        assert good_login.status_code == 200
        assert client.get("/api/auth/me").status_code == 200


def test_end_to_end_api_upload_screen_charts_export_and_review(tmp_path: Path) -> None:
    app = create_app(db_path=tmp_path / "test_e2e.db")
    with TestClient(app) as client:
        demo = client.post("/api/auth/demo")
        assert demo.status_code == 200

        # Upload real TXT resume via multipart upload
        resp = client.post(
            "/api/resumes/upload",
            files=[
                (
                    "files",
                    (
                        "dev_candidate.txt",
                        b"Siddharth Rao\nEmail: sid@example.com\nPhone: +91 98765 11122\n"
                        b"EDUCATION\nB.Tech Computer Science\n"
                        b"SKILLS\nPython, Scikit-learn, NLTK, TF-IDF, Streamlit, Git\n"
                        b"EXPERIENCE\n2 years ML Engineer",
                        "text/plain",
                    ),
                )
            ],
        )
        assert resp.status_code == 200
        assert resp.json()["uploaded"][0]["email"].startswith("s***@")

        # Also load sample resumes
        samples = client.post("/api/resumes/load-samples")
        assert samples.status_code == 200
        assert samples.json()["loaded_count"] >= 8

        # Update JD
        jd_resp = client.put(
            "/api/jd",
            json={
                "job_title": "AI / ML Engineer",
                "raw_text": "Seeking an AI / ML Engineer with Python, Scikit-learn, NLTK, TF-IDF, and Streamlit experience. Minimum 1 year.",
                "custom_required_skills": ["python", "scikit-learn", "nltk", "tf-idf"],
                "min_experience_years": 1.0,
            },
        )
        assert jd_resp.status_code == 200

        # Run screening pipeline
        scr = client.post("/api/screening/run", json={"n_clusters": 3, "prefer_spacy": False})
        assert scr.status_code == 200
        bundle = scr.json()["bundle"]
        assert len(bundle["ranked_matches"]) >= 9
        top_id = bundle["ranked_matches"][0]["resume_id"]

        # Human review override
        rev = client.put(
            f"/api/candidates/{top_id}/review",
            json={"status": "Shortlisted (Human Verified)", "notes": "Strong NLP match"},
        )
        assert rev.status_code == 200
        latest = client.get("/api/screening/latest").json()["bundle"]
        assert latest["ranked_matches"][0]["human_review_status"] == "Shortlisted (Human Verified)"

        # Charts & CSV Export
        for chart_name in ("ranking", "categories", "skill_gap", "confusion_matrix", "clusters"):
            c_resp = client.get(f"/api/charts/{chart_name}")
            assert c_resp.status_code == 200
            assert c_resp.headers["content-type"] == "image/png"
            assert c_resp.content.startswith(b"\x89PNG")

        csv_resp = client.get("/api/export/csv")
        assert csv_resp.status_code == 200
        assert "candidate_name" in csv_resp.text

        dash_resp = client.get("/api/dashboard")
        assert dash_resp.status_code == 200
        assert dash_resp.json()["total_resumes"] >= 9
        assert dash_resp.json()["has_screening"] is True


def test_multi_user_concurrent_isolation(tmp_path: Path) -> None:
    app = create_app(db_path=tmp_path / "test_concurrent.db")
    with TestClient(app) as client:
        t1 = client.post(
            "/api/auth/register",
            json={
                "full_name": "User One",
                "username": "user_one",
                "email": "u1@example.com",
                "password": "Password123!",
            },
        ).json()["token"]
        t2 = client.post(
            "/api/auth/register",
            json={
                "full_name": "User Two",
                "username": "user_two",
                "email": "u2@example.com",
                "password": "Password123!",
            },
        ).json()["token"]

        def run_for_user(token: str, filename: str, candidate_text: bytes) -> list[str]:
            headers = {"Authorization": f"Bearer {token}"}
            up = client.post(
                "/api/resumes/upload",
                headers=headers,
                files=[("files", (filename, candidate_text, "text/plain"))],
            )
            assert up.status_code == 200
            scr = client.post("/api/screening/run", headers=headers, json={"n_clusters": 2})
            assert scr.status_code == 200
            return [m["candidate_name"] for m in scr.json()["bundle"]["ranked_matches"]]

        with ThreadPoolExecutor(max_workers=2) as pool:
            f1 = pool.submit(
                run_for_user,
                t1,
                "alice.txt",
                b"Alice Alpha\nEmail: alice@example.com\nSkills: Python, Scikit-learn, NLTK",
            )
            f2 = pool.submit(
                run_for_user,
                t2,
                "bob.txt",
                b"Bob Beta\nEmail: bob@example.com\nSkills: React, TypeScript, CSS",
            )
            names_1 = f1.result()
            names_2 = f2.result()

        assert names_1 == ["Alice Alpha"]
        assert names_2 == ["Bob Beta"]


def test_lazy_state_fallback_without_lifespan(tmp_path: Path) -> None:
    """Ensure API endpoints work even when Uvicorn is started with --lifespan off."""
    app = create_app(db_path=tmp_path / "no_lifespan.db")
    # Use TestClient without entering context manager so lifespan startup is skipped
    client = TestClient(app)
    assert client.get("/api/health").status_code == 200
    demo = client.post("/api/auth/demo")
    assert demo.status_code == 200
    hdr = {"Authorization": f"Bearer {demo.json()['token']}"}
    assert client.post("/api/resumes/load-samples", headers=hdr).status_code == 200
    scr = client.post("/api/screening/run", headers=hdr, json={"n_clusters": 3})
    assert scr.status_code == 200
    assert len(scr.json()["bundle"]["ranked_matches"]) >= 8


def test_vercel_configuration_and_serverless_env(monkeypatch, tmp_path: Path) -> None:
    import importlib
    import tomllib

    import backend.app as backend_app
    import src.config as src_config

    import main as root_main

    pyproject_path = Path(__file__).resolve().parent.parent / "pyproject.toml"
    assert pyproject_path.exists()
    parsed_toml = tomllib.loads(pyproject_path.read_text(encoding="utf-8"))
    assert parsed_toml["project"]["requires-python"] == ">=3.12"
    deps_joined = " ".join(parsed_toml["project"]["dependencies"]).lower()
    for pkg in ("fastapi", "uvicorn", "python-multipart", "scikit-learn", "nltk", "numpy", "pandas", "matplotlib", "seaborn", "pdfplumber", "pypdf2", "python-docx"):
        assert pkg in deps_joined
    assert parsed_toml["tool"]["vercel"]["entrypoint"] == "backend.app:app"
    assert parsed_toml["tool"]["vercel"]["fastapi"]["static"]["cdn"] is False
    assert root_main.app is backend_app.app

    monkeypatch.setenv("VERCEL", "1")
    monkeypatch.setenv("VERCEL_ENV", "production")
    monkeypatch.setenv("VERCEL_URL", "smart-resume.vercel.app")
    importlib.reload(src_config)
    try:
        assert src_config.IS_SERVERLESS is True
        assert str(src_config.UPLOADS_DIR).startswith(str(Path(src_config.tempfile.gettempdir())))
        assert backend_app._is_https_env() is True
        origins, regex = backend_app._resolve_allowed_origins()
        assert "https://smart-resume.vercel.app" in origins
        assert regex is not None

        # Verify .vercelignore keeps backend/app.py and frontend assets while ignoring root /app.py
        vercelignore = (Path(__file__).resolve().parent.parent / ".vercelignore").read_text(encoding="utf-8").splitlines()
        assert "/app.py" in vercelignore
        assert "app.py" not in vercelignore

        # Verify FastAPI app boots and serves /, /api/health, /docs, /static under serverless env
        serverless_app = backend_app.create_app(db_path=tmp_path / "vercel_sim.db")
        with TestClient(serverless_app) as client:
            home = client.get("/")
            assert home.status_code == 200
            assert "Smart Resume Screening System" in home.text

            health = client.get("/api/health")
            assert health.status_code == 200
            assert health.json()["status"] == "ok"

            docs = client.get("/docs")
            assert docs.status_code == 200

            css = client.get("/static/css/styles.css")
            assert css.status_code == 200
            assert "text/css" in css.headers["content-type"]

            js = client.get("/static/js/app.js")
            assert js.status_code == 200
            assert "javascript" in js.headers["content-type"]
    finally:
        monkeypatch.delenv("VERCEL", raising=False)
        monkeypatch.delenv("VERCEL_ENV", raising=False)
        monkeypatch.delenv("VERCEL_URL", raising=False)
        importlib.reload(src_config)


def test_jwt_stateless_cross_instance_auth_and_expiration(monkeypatch, tmp_path: Path) -> None:
    """Verify signed HS256 JWTs authenticate cleanly across separate serverless instances."""
    from backend.auth import create_access_token, decode_access_token

    monkeypatch.setenv("VERCEL", "1")
    monkeypatch.setenv("VERCEL_ENV", "production")
    monkeypatch.setenv("VERCEL_URL", "smart-resume.vercel.app")
    monkeypatch.setenv("VERCEL_PROJECT_ID", "prj_test_vercel")
    monkeypatch.setenv("SRSS_ENABLE_DEMO_LOGIN", "1")

    app_a = create_app(db_path=tmp_path / "instance_a.db")
    app_b = create_app(db_path=tmp_path / "instance_b.db")

    with TestClient(app_a) as client_a, TestClient(app_b) as client_b:
        # 1. Demo recruiter login on Instance A must authenticate on Instance B without shared /tmp DB
        demo = client_a.post("/api/auth/demo")
        assert demo.status_code == 200
        demo_token = demo.json()["token"]
        assert len(demo_token.split(".")) == 3
        claims = decode_access_token(demo_token)
        assert claims is not None
        assert claims["email"] == "recruiter@smartscreen.ai"

        headers = {"Authorization": f"Bearer {demo_token}"}
        for endpoint in (
            "/api/auth/me",
            "/api/resumes?reveal_pii=false",
            "/api/jd",
            "/api/jd/templates",
            "/api/screening/latest",
            "/api/dashboard",
        ):
            resp = client_b.get(endpoint, headers=headers)
            assert resp.status_code == 200, f"{endpoint} failed on secondary instance: {resp.text}"

        # 2. Newly registered account on Instance A must also authenticate on Instance B
        reg = client_a.post(
            "/api/auth/register",
            json={
                "full_name": "Serverless Tester",
                "username": "serverless_user",
                "email": "serverless_user@example.com",
                "password": "StrongPassword123!",
            },
        )
        assert reg.status_code == 200
        reg_token = reg.json()["token"]
        me_b = client_b.get("/api/auth/me", headers={"Authorization": f"Bearer {reg_token}"})
        assert me_b.status_code == 200
        assert me_b.json()["user"]["email"] == "serverless_user@example.com"

        # 3. Tampered or expired JWTs must be rejected with 401
        tampered = f"{reg_token[:-4]}xxxx"
        assert client_b.get("/api/auth/me", headers={"Authorization": f"Bearer {tampered}"}).status_code == 401

        expired_token, _ = create_access_token(reg.json()["user"], ttl_hours=-1)
        assert client_b.get("/api/auth/me", headers={"Authorization": f"Bearer {expired_token}"}).status_code == 401

        # 4. Logout revokes the token cleanly
        assert client_a.post("/api/auth/logout", headers=headers).status_code == 200
        assert client_a.get("/api/auth/me", headers=headers).status_code == 401
