"""Cloud-Deployable FastAPI Application with Auth, Multi-User Isolation, and Responsive UI."""

from __future__ import annotations

import os
import re
import threading
from contextlib import asynccontextmanager
from dataclasses import asdict
from pathlib import Path

from fastapi import Depends, FastAPI, File, HTTPException, Query, Request, Response, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from backend.auth import (
    REMEMBER_ME_HOURS,
    SESSION_COOKIE_NAME,
    create_user_session,
    ensure_demo_recruiter,
    extract_candidate_tokens,
    get_current_user,
    get_db,
    hash_password,
    hash_session_token,
    maybe_refresh_session,
    resolve_db,
    verify_password,
)
from backend.charts import (
    render_category_distribution_png,
    render_clusters_png,
    render_confusion_matrix_png,
    render_ranking_chart_png,
    render_skill_gap_matrix_png,
)
from backend.db import Database, DatabaseIntegrityError
from src.classifier import ResumeCategoryClassifier
from src.clusterer import cluster_resumes
from src.config import BASE_DIR, HUMAN_REVIEW_STATUSES, JOB_DESCRIPTIONS_DIR, SAMPLE_RESUMES_DIR
from src.feature_extractor import extract_tfidf_features
from src.jd_manager import parse_job_description
from src.parser import ParsedResume, ResumeParseError, mask_pii, parse_resume_bytes, parse_resume_file
from src.pipeline import ScreeningBundle, run_screening_pipeline
from src.preprocessor import TextPreprocessor
from src.storage import ensure_runtime_dirs, export_rankings_csv, save_uploaded_resume

FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"
STATIC_DIR = FRONTEND_DIR / "static"
DIST_DIR = FRONTEND_DIR / "dist"
DIST_ASSETS_DIR = DIST_DIR / "assets"


# ---- Request Schemas ----

class RegisterRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=80)
    username: str = Field(min_length=3, max_length=40)
    email: str = Field(min_length=5, max_length=120)
    password: str = Field(min_length=8, max_length=128)
    remember_me: bool = Field(default=True)


class LoginRequest(BaseModel):
    email_or_username: str = Field(min_length=3, max_length=120)
    password: str = Field(min_length=4, max_length=128)
    remember_me: bool = Field(default=True)


class JobDescriptionUpdate(BaseModel):
    job_title: str = Field(default="", max_length=120)
    raw_text: str = Field(min_length=20)
    custom_required_skills: list[str] = Field(default_factory=list)
    min_experience_years: float | None = Field(default=None, ge=0.0, le=30.0)


class RunScreeningRequest(BaseModel):
    n_clusters: int = Field(default=3, ge=2, le=10)
    prefer_spacy: bool = Field(default=False)


class ReclusterRequest(BaseModel):
    n_clusters: int = Field(default=3, ge=2, le=10)


class EvaluateClassifierRequest(BaseModel):
    cv_folds: int = Field(default=5, ge=2, le=6)


class ReviewOverrideRequest(BaseModel):
    status: str
    notes: str = Field(default="", max_length=1000)


# ---- Serialization Helpers ----

def _serialize_bundle(bundle: ScreeningBundle) -> dict:
    return {
        "job_description": bundle.job_description.to_dict(),
        "jd_preprocessing": {
            "backend_used": bundle.jd_preprocessing.backend_used,
            "token_count": len(bundle.jd_preprocessing.tokens),
            "filtered_count": len(bundle.jd_preprocessing.filtered_tokens),
            "lemmatized_sample": bundle.jd_preprocessing.lemmatized_tokens[:40],
        },
        "resume_preprocessings": {
            rid: {
                "backend_used": prep.backend_used,
                "token_count": len(prep.tokens),
                "filtered_count": len(prep.filtered_tokens),
                "lemmatized_count": len(prep.lemmatized_tokens),
                "cleaned_text_preview": prep.cleaned_text[:1200],
                "lemmatized_sample": prep.lemmatized_tokens[:60],
            }
            for rid, prep in bundle.resume_preprocessings.items()
        },
        "jd_top_terms": bundle.tfidf_features.jd_top_terms,
        "ranked_matches": [m.to_dict() for m in bundle.ranked_matches],
        "classifications": {
            rid: asdict(pred) for rid, pred in bundle.classifications.items()
        },
        "classification_evaluation": bundle.classification_evaluation.to_dict(),
        "clustering": {
            "requested_k": bundle.clustering.requested_k,
            "effective_k": bundle.clustering.effective_k,
            "inertia": bundle.clustering.inertia,
            "silhouette_score": bundle.clustering.silhouette_score,
            "note": bundle.clustering.note,
            "assignments": [asdict(a) for a in bundle.clustering.assignments],
            "summaries": [asdict(s) for s in bundle.clustering.summaries],
        },
        "class_distribution_training": bundle.class_distribution_training,
    }


def _resume_public_view(res_dict: dict, reveal_pii: bool = False) -> dict:
    item = dict(res_dict)
    if not reveal_pii:
        item["email"] = mask_pii(item.get("email", "Not Provided"), "email")
        item["phone"] = mask_pii(item.get("phone", "Not Provided"), "phone")
    return item


def _load_default_jd_for_user(db: Database, user_id: int) -> dict:
    existing = db.get_jd(user_id)
    if existing:
        return existing
    default_path = JOB_DESCRIPTIONS_DIR / "ml_engineer_jd.txt"
    raw = default_path.read_text(encoding="utf-8") if default_path.exists() else (
        "Job Title: Junior AI / ML Engineer\nRequired Skills: Python, Scikit-learn, NLP, TF-IDF, Streamlit."
    )
    parsed = parse_job_description(raw)
    db.save_jd(
        user_id=user_id,
        job_title=parsed.job_title,
        raw_text=parsed.raw_text,
        custom_skills=parsed.required_skills,
        min_experience_years=parsed.min_experience_years,
        parsed_jd=parsed.to_dict(),
    )
    return db.get_jd(user_id)  # type: ignore[return-value]


def _is_https_env() -> bool:
    explicit = os.environ.get("SRSS_COOKIE_SECURE")
    if explicit is not None:
        return explicit.lower() == "true"
    return bool(os.environ.get("VERCEL") or os.environ.get("VERCEL_ENV"))


def _resolve_allowed_origins() -> tuple[list[str], str | None]:
    explicit = os.environ.get("SRSS_ALLOWED_ORIGINS", "").strip()
    if explicit and explicit != "*":
        return [o.strip() for o in explicit.split(",") if o.strip()], None

    origins = [
        "http://localhost:8000",
        "http://127.0.0.1:8000",
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
    ]
    for env_key in ("VERCEL_URL", "VERCEL_PROJECT_PRODUCTION_URL", "VERCEL_BRANCH_URL"):
        host = os.environ.get(env_key, "").strip()
        if host:
            origins.append(f"https://{host}" if not host.startswith("http") else host)
    return list(dict.fromkeys(origins)), r"https://.*\.vercel\.app"


def _set_auth_cookie(response: Response, token: str, remember_me: bool = True) -> None:
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
        secure=_is_https_env(),
        max_age=(REMEMBER_ME_HOURS * 3600) if remember_me else None,
        path="/",
    )


_CLF_INIT_LOCK = threading.Lock()


def _resolve_classifier(application: FastAPI) -> ResumeCategoryClassifier:
    clf = getattr(application.state, "classifier", None)
    if clf is not None:
        return clf
    with _CLF_INIT_LOCK:
        clf = getattr(application.state, "classifier", None)
        if clf is None:
            clf = ResumeCategoryClassifier()
            clf.train_and_evaluate(cv_folds=5)
            application.state.classifier = clf
        return clf


def create_app(db_path: Path | str | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        ensure_runtime_dirs()
        resolve_db(app)
        _resolve_classifier(app)
        yield

    application = FastAPI(
        title="Smart Resume Screening System API",
        version="2.0.0",
        description="Cross-platform NLP & Machine Learning Recruitment API",
        lifespan=lifespan,
    )
    application.state.db_path = db_path

    allowed_origins, allow_origin_regex = _resolve_allowed_origins()

    application.add_middleware(GZipMiddleware, minimum_size=800)
    application.add_middleware(
        CORSMiddleware,
        allow_origins=allowed_origins,
        allow_origin_regex=allow_origin_regex,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["*"],
    )

    @application.middleware("http")
    async def add_security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    # ---- Health & Frontend ----

    @application.get("/api/health")
    def health_check(request: Request) -> dict:
        db = resolve_db(request.app)
        return {
            "status": "ok",
            "service": "smart-resume-screening-system",
            "version": "2.0.0",
            "database": db.backend_name,
            "persistent_storage": db.is_persistent,
        }

    def _resolve_index_file() -> Path | None:
        dist_index = DIST_DIR / "index.html"
        if dist_index.exists():
            return dist_index
        dev_index = FRONTEND_DIR / "index.html"
        return dev_index if dev_index.exists() else None

    @application.get("/")
    def serve_index():
        index_file = _resolve_index_file()
        if not index_file:
            return JSONResponse({"detail": "Frontend assets not found"}, status_code=404)
        return FileResponse(index_file)

    if DIST_ASSETS_DIR.is_dir():
        application.mount("/assets", StaticFiles(directory=str(DIST_ASSETS_DIR)), name="assets")
    if STATIC_DIR.is_dir():
        application.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    # ---- Authentication ----

    @application.post("/api/auth/register")
    def register(payload: RegisterRequest, response: Response, db: Database = Depends(get_db)) -> dict:
        if not re.match(r"^[A-Za-z0-9._-]+$", payload.username):
            raise HTTPException(status_code=400, detail="Username may only contain letters, numbers, '.', '_', '-'.")
        if "@" not in payload.email or "." not in payload.email.split("@")[-1]:
            raise HTTPException(status_code=400, detail="Please enter a valid email address.")
        if db.get_user_by_email(payload.email):
            raise HTTPException(status_code=409, detail="An account with this email already exists.")
        if db.get_user_by_username(payload.username):
            raise HTTPException(status_code=409, detail="Username is already taken.")

        try:
            user = db.create_user(
                username=payload.username,
                email=payload.email,
                full_name=payload.full_name,
                password_hash=hash_password(payload.password),
            )
        except DatabaseIntegrityError as exc:
            raise HTTPException(
                status_code=409,
                detail="An account with this email or username already exists.",
            ) from exc

        raw_token, expires_at = create_user_session(
            db, user["id"], user=user, remember_me=payload.remember_me
        )
        _set_auth_cookie(response, raw_token, remember_me=payload.remember_me)
        return {
            "token": raw_token,
            "expires_at": expires_at,
            "remember_me": payload.remember_me,
            "user": {
                "id": user["id"],
                "username": user["username"],
                "email": user["email"],
                "full_name": user["full_name"],
                "role": user["role"],
            },
        }

    @application.post("/api/auth/login")
    def login(payload: LoginRequest, response: Response, db: Database = Depends(get_db)) -> dict:
        ident = payload.email_or_username.strip()
        user = db.get_user_by_email(ident) if "@" in ident else db.get_user_by_username(ident)
        if not user or not verify_password(payload.password, user["password_hash"]):
            raise HTTPException(status_code=401, detail="Invalid email/username or password.")

        raw_token, expires_at = create_user_session(
            db, user["id"], user=user, remember_me=payload.remember_me
        )
        _set_auth_cookie(response, raw_token, remember_me=payload.remember_me)
        return {
            "token": raw_token,
            "expires_at": expires_at,
            "remember_me": payload.remember_me,
            "user": {
                "id": user["id"],
                "username": user["username"],
                "email": user["email"],
                "full_name": user["full_name"],
                "role": user["role"],
            },
        }

    @application.post("/api/auth/demo")
    def demo_login(response: Response, db: Database = Depends(get_db)) -> dict:
        from backend.auth import _demo_login_enabled

        if not _demo_login_enabled():
            raise HTTPException(status_code=404, detail="Demo login is disabled.")

        user = ensure_demo_recruiter(db)
        raw_token, expires_at = create_user_session(
            db, user["id"], user=user, remember_me=True
        )
        _set_auth_cookie(response, raw_token, remember_me=True)
        return {
            "token": raw_token,
            "expires_at": expires_at,
            "remember_me": True,
            "user": {
                "id": user["id"],
                "username": user["username"],
                "email": user["email"],
                "full_name": user["full_name"],
                "role": user["role"],
            },
        }

    @application.post("/api/auth/logout")
    def logout(
        response: Response,
        candidates: list[tuple[str, str]] = Depends(extract_candidate_tokens),
        db: Database = Depends(get_db),
    ) -> dict:
        for _source, tok in candidates:
            db.revoke_token(hash_session_token(tok))
        response.delete_cookie(
            SESSION_COOKIE_NAME,
            path="/",
            httponly=True,
            samesite="lax",
            secure=_is_https_env(),
        )
        return {"status": "logged_out"}

    @application.get("/api/auth/me")
    def auth_me(
        request: Request,
        response: Response,
        user: dict = Depends(get_current_user),
        db: Database = Depends(get_db),
    ) -> dict:
        refreshed = maybe_refresh_session(request, db, user)
        result: dict = {
            "user": user,
            "remember_me": bool(user.get("remember_me", True)),
        }
        if refreshed:
            new_token, new_expires_at, remember_me = refreshed
            _set_auth_cookie(response, new_token, remember_me=remember_me)
            result["token"] = new_token
            result["expires_at"] = new_expires_at
        return result

    # ---- Resumes ----

    @application.get("/api/resumes")
    def list_user_resumes(
        reveal_pii: bool = Query(default=False),
        user: dict = Depends(get_current_user),
        db: Database = Depends(get_db),
    ) -> dict:
        items = db.list_resumes(user["id"])
        return {"resumes": [_resume_public_view(r, reveal_pii=reveal_pii) for r in items]}

    @application.post("/api/resumes/upload")
    async def upload_resumes(
        files: list[UploadFile] = File(...),
        user: dict = Depends(get_current_user),
        db: Database = Depends(get_db),
    ) -> dict:
        if not files:
            raise HTTPException(status_code=400, detail="No files uploaded.")

        uploaded = []
        errors = []
        for uf in files:
            filename = uf.filename or "resume.txt"
            try:
                raw_bytes = await uf.read()
                save_uploaded_resume(f"user_{user['id']}_{filename}", raw_bytes)
                parsed = parse_resume_bytes(filename, raw_bytes)
                db.upsert_resume(user["id"], parsed.to_dict())
                uploaded.append(_resume_public_view(parsed.to_dict(), reveal_pii=False))
            except ResumeParseError as exc:
                errors.append({"filename": filename, "error": str(exc)})
            except Exception as exc:
                errors.append({"filename": filename, "error": f"Unexpected parse failure: {exc}"})

        if not uploaded and errors:
            raise HTTPException(status_code=400, detail=errors[0]["error"])
        return {"uploaded": uploaded, "errors": errors, "total_resumes": len(db.list_resumes(user["id"]))}

    @application.post("/api/resumes/load-samples")
    def load_sample_resumes(
        user: dict = Depends(get_current_user),
        db: Database = Depends(get_db),
    ) -> dict:
        sample_files = sorted(SAMPLE_RESUMES_DIR.glob("*"))
        loaded = []
        for path in sample_files:
            if path.suffix.lower() in {".pdf", ".docx", ".txt"}:
                try:
                    parsed = parse_resume_file(path)
                    db.upsert_resume(user["id"], parsed.to_dict())
                    loaded.append(_resume_public_view(parsed.to_dict(), reveal_pii=False))
                except ResumeParseError:
                    continue
        return {"loaded_count": len(loaded), "resumes": loaded}

    @application.delete("/api/resumes")
    def delete_user_resumes(
        user: dict = Depends(get_current_user),
        db: Database = Depends(get_db),
    ) -> dict:
        db.clear_resumes(user["id"])
        return {"status": "cleared"}

    # ---- Job Description ----

    @application.get("/api/jd/templates")
    def list_jd_templates(user: dict = Depends(get_current_user)) -> dict:
        templates = []
        for path in sorted(JOB_DESCRIPTIONS_DIR.glob("*.txt")):
            templates.append(
                {
                    "id": path.stem,
                    "name": path.stem.replace("_", " ").title(),
                    "raw_text": path.read_text(encoding="utf-8"),
                }
            )
        return {"templates": templates}

    @application.get("/api/jd")
    def get_user_jd(
        user: dict = Depends(get_current_user),
        db: Database = Depends(get_db),
    ) -> dict:
        return {"jd": _load_default_jd_for_user(db, user["id"])}

    @application.put("/api/jd")
    def update_user_jd(
        payload: JobDescriptionUpdate,
        user: dict = Depends(get_current_user),
        db: Database = Depends(get_db),
    ) -> dict:
        try:
            parsed = parse_job_description(
                raw_text=payload.raw_text,
                job_title=payload.job_title,
                custom_required_skills=payload.custom_required_skills or None,
                min_experience_override=payload.min_experience_years,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        db.save_jd(
            user_id=user["id"],
            job_title=parsed.job_title,
            raw_text=parsed.raw_text,
            custom_skills=parsed.required_skills,
            min_experience_years=parsed.min_experience_years,
            parsed_jd=parsed.to_dict(),
        )
        return {"jd": db.get_jd(user["id"])}

    # ---- Screening Pipeline, Classification & Clustering ----

    @application.post("/api/screening/run")
    def run_user_screening(
        payload: RunScreeningRequest,
        request: Request,
        user: dict = Depends(get_current_user),
        db: Database = Depends(get_db),
    ) -> dict:
        resume_dicts = db.list_resumes(user["id"])
        if not resume_dicts:
            raise HTTPException(
                status_code=400,
                detail="No resumes in workspace. Upload resumes or load sample resumes first.",
            )
        resumes = [ParsedResume(**rd) for rd in resume_dicts]
        jd_record = _load_default_jd_for_user(db, user["id"])
        overrides = db.get_review_overrides(user["id"])

        bundle = run_screening_pipeline(
            resumes=resumes,
            jd_text=jd_record["raw_text"],
            jd_title=jd_record["job_title"],
            custom_required_skills=jd_record["custom_skills"] or None,
            min_experience_override=jd_record["min_experience_years"],
            n_clusters=payload.n_clusters,
            prefer_spacy=payload.prefer_spacy,
            existing_overrides=overrides,
            classifier=_resolve_classifier(request.app),
        )
        serialized = _serialize_bundle(bundle)
        db.save_screening_bundle(user["id"], serialized)
        return {"bundle": serialized}

    @application.get("/api/screening/latest")
    def get_latest_screening(
        user: dict = Depends(get_current_user),
        db: Database = Depends(get_db),
    ) -> dict:
        bundle = db.get_screening_bundle(user["id"])
        return {"bundle": bundle}

    @application.post("/api/screening/recluster")
    def recluster_user_resumes(
        payload: ReclusterRequest,
        user: dict = Depends(get_current_user),
        db: Database = Depends(get_db),
    ) -> dict:
        bundle = db.get_screening_bundle(user["id"])
        resumes = [ParsedResume(**rd) for rd in db.list_resumes(user["id"])]
        if not bundle or not resumes:
            raise HTTPException(status_code=400, detail="Run screening before adjusting K-Means clusters.")

        prep = TextPreprocessor()
        jd_proc = prep.preprocess(bundle["job_description"]["raw_text"]).processed_text
        res_procs = [prep.preprocess(r.raw_text).processed_text or r.raw_text.lower() for r in resumes]
        feats = extract_tfidf_features(jd_proc, res_procs)
        clustering = cluster_resumes(
            resume_ids=[r.resume_id for r in resumes],
            candidate_names=[r.candidate_name for r in resumes],
            tfidf_matrix=feats.matrix,
            feature_names=feats.feature_names,
            requested_k=payload.n_clusters,
        )
        bundle["clustering"] = {
            "requested_k": clustering.requested_k,
            "effective_k": clustering.effective_k,
            "inertia": clustering.inertia,
            "silhouette_score": clustering.silhouette_score,
            "note": clustering.note,
            "assignments": [asdict(a) for a in clustering.assignments],
            "summaries": [asdict(s) for s in clustering.summaries],
        }
        db.save_screening_bundle(user["id"], bundle)
        return {"clustering": bundle["clustering"]}

    @application.post("/api/classification/evaluate")
    def evaluate_classifier(
        payload: EvaluateClassifierRequest,
        request: Request,
        user: dict = Depends(get_current_user),
        db: Database = Depends(get_db),
    ) -> dict:
        clf = ResumeCategoryClassifier()
        eval_res = clf.train_and_evaluate(cv_folds=payload.cv_folds)
        request.app.state.classifier = clf
        eval_dict = eval_res.to_dict()

        bundle = db.get_screening_bundle(user["id"])
        if bundle:
            bundle["classification_evaluation"] = eval_dict
            db.save_screening_bundle(user["id"], bundle)
        return {"classification_evaluation": eval_dict}

    @application.put("/api/candidates/{resume_id}/review")
    def update_candidate_review(
        resume_id: str,
        payload: ReviewOverrideRequest,
        user: dict = Depends(get_current_user),
        db: Database = Depends(get_db),
    ) -> dict:
        if payload.status not in HUMAN_REVIEW_STATUSES:
            raise HTTPException(status_code=400, detail=f"Invalid status. Allowed: {HUMAN_REVIEW_STATUSES}")
        db.set_review_override(user["id"], resume_id, payload.status, payload.notes.strip())
        bundle = db.get_screening_bundle(user["id"])
        if bundle:
            for item in bundle.get("ranked_matches", []):
                if item["resume_id"] == resume_id:
                    item["human_review_status"] = payload.status
                    item["reviewer_notes"] = payload.notes.strip()
            db.save_screening_bundle(user["id"], bundle)
        return {"resume_id": resume_id, "status": payload.status, "notes": payload.notes.strip()}

    @application.get("/api/export/csv")
    def export_csv(
        reveal_pii: bool = Query(default=False),
        user: dict = Depends(get_current_user),
        db: Database = Depends(get_db),
    ):
        bundle = db.get_screening_bundle(user["id"])
        if not bundle:
            raise HTTPException(status_code=400, detail="Run screening before exporting CSV.")
        resumes_by_id = {r["resume_id"]: r for r in db.list_resumes(user["id"])}
        cluster_by_id = {
            a["resume_id"]: a["cluster_label"]
            for a in bundle.get("clustering", {}).get("assignments", [])
        }
        rows = []
        for match in bundle.get("ranked_matches", []):
            rid = match["resume_id"]
            row = dict(match)
            row["predicted_category"] = (
                bundle.get("classifications", {}).get(rid, {}).get("predicted_category", "")
            )
            row["cluster_label"] = cluster_by_id.get(rid, "")
            res = resumes_by_id.get(rid)
            if res:
                row["email"] = res["email"] if reveal_pii else mask_pii(res["email"], "email")
                row["phone"] = res["phone"] if reveal_pii else mask_pii(res["phone"], "phone")
            rows.append(row)

        csv_text = export_rankings_csv(rows, mask_pii_fields=not reveal_pii)
        return Response(
            content=csv_text,
            media_type="text/csv",
            headers={"Content-Disposition": 'attachment; filename="candidate_rankings.csv"'},
        )

    @application.get("/api/charts/{chart_type}")
    def get_chart_png(
        chart_type: str,
        user: dict = Depends(get_current_user),
        db: Database = Depends(get_db),
    ):
        bundle = db.get_screening_bundle(user["id"])
        if not bundle:
            raise HTTPException(status_code=400, detail="No screening data available for charts.")

        if chart_type == "ranking":
            img = render_ranking_chart_png(bundle.get("ranked_matches", []))
        elif chart_type == "categories":
            img = render_category_distribution_png(bundle.get("classifications", {}))
        elif chart_type == "skill_gap":
            img = render_skill_gap_matrix_png(
                bundle.get("job_description", {}).get("required_skills", []),
                bundle.get("ranked_matches", []),
            )
        elif chart_type == "confusion_matrix":
            img = render_confusion_matrix_png(bundle.get("classification_evaluation", {}))
        elif chart_type == "clusters":
            img = render_clusters_png(bundle.get("clustering", {}))
        else:
            raise HTTPException(status_code=404, detail="Unknown chart type.")

        return Response(content=img, media_type="image/png")

    @application.get("/api/dashboard")
    def get_dashboard_summary(
        user: dict = Depends(get_current_user),
        db: Database = Depends(get_db),
    ) -> dict:
        resumes = db.list_resumes(user["id"])
        jd = _load_default_jd_for_user(db, user["id"])
        bundle = db.get_screening_bundle(user["id"])
        ranked = bundle.get("ranked_matches", []) if bundle else []
        avg_sim = (
            round(sum(r["similarity_score_pct"] for r in ranked) / len(ranked), 2)
            if ranked
            else 0.0
        )
        shortlisted = sum(
            1
            for r in ranked
            if r.get("human_review_status") == "Shortlisted (Human Verified)"
            or (
                r.get("human_review_status") == "Pending Review"
                and r.get("combined_match_pct", 0) >= 55.0
            )
        )
        return {
            "total_resumes": len(resumes),
            "candidates_analyzed": len(ranked),
            "average_similarity_pct": avg_sim,
            "shortlisted_count": shortlisted,
            "top_candidate": ranked[0] if ranked else None,
            "job_description": jd,
            "has_screening": bool(bundle),
        }

    @application.get("/{full_path:path}")
    def serve_react_spa_routes(full_path: str):
        if full_path.startswith(("api", "assets", "static")) or full_path in (
            "docs",
            "docs/oauth2-redirect",
            "redoc",
            "openapi.json",
        ):
            raise HTTPException(status_code=404, detail="Not found")
        index_file = _resolve_index_file()
        if not index_file:
            raise HTTPException(status_code=404, detail="Frontend assets not found")
        return FileResponse(index_file)

    return application


app = create_app()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        app,
        host=os.environ.get("HOST", "127.0.0.1"),
        port=int(os.environ.get("PORT", "8000")),
        log_level=os.environ.get("LOG_LEVEL", "info"),
    )
