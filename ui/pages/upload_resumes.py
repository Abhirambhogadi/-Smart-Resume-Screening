"""Page 2: Upload Resumes (Module 1)."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src.config import SAMPLE_RESUMES_DIR
from src.parser import ResumeParseError, mask_pii, parse_resume_bytes, parse_resume_file
from src.storage import save_uploaded_resume
from ui.components import render_page_header


def render_upload_resumes(run_pipeline_fn) -> None:
    render_page_header(
        "Upload & Parse Resumes",
        "Upload multiple candidate resumes (PDF, DOCX, TXT) or load built-in sample resumes for instant testing.",
    )

    col_left, col_right = st.columns([1.6, 1.0])
    with col_left:
        st.markdown('<div class="panel-card">', unsafe_allow_html=True)
        st.subheader("Drag & Drop Candidate Resumes")
        uploaded_files = st.file_uploader(
            "Select one or more resumes (PDF, DOCX, TXT)",
            type=["pdf", "docx", "txt"],
            accept_multiple_files=True,
            help="Maximum 10 MB per file. Scanned image-only PDFs are flagged with clear error messages.",
        )

        btn_c1, btn_c2, btn_c3 = st.columns(3)
        with btn_c1:
            process_btn = st.button("Process Uploaded Files", type="primary", use_container_width=True)
        with btn_c2:
            load_samples_btn = st.button("Load Sample Resumes (8)", use_container_width=True)
        with btn_c3:
            clear_btn = st.button("Clear All Resumes", use_container_width=True)
        st.markdown("</div>", unsafe_allow_html=True)

    with col_right:
        st.markdown('<div class="panel-card">', unsafe_allow_html=True)
        st.subheader("Privacy & Pipeline Options")
        mask_mode = st.toggle(
            "Mask Candidate PII (Email & Phone)",
            value=st.session_state.get("mask_pii", True),
            help="Protects personal contact details in overview tables and CSV exports.",
        )
        st.session_state["mask_pii"] = mask_mode
        prefer_spacy = st.toggle(
            "Prefer spaCy NLP (falls back to NLTK if model absent)",
            value=st.session_state.get("prefer_spacy", False),
        )
        st.session_state["prefer_spacy"] = prefer_spacy

        run_after = st.button(
            "Run Screening Pipeline Now",
            type="primary",
            use_container_width=True,
            disabled=not bool(st.session_state.get("resumes")),
        )
        st.markdown("</div>", unsafe_allow_html=True)

    if clear_btn:
        st.session_state["resumes"] = []
        st.session_state["screening_bundle"] = None
        st.success("Cleared uploaded resumes and previous screening results.")

    if load_samples_btn:
        sample_files = sorted(SAMPLE_RESUMES_DIR.glob("*"))
        if not sample_files:
            st.error(f"No sample resumes found in {SAMPLE_RESUMES_DIR}.")
        else:
            parsed_list = []
            progress = st.progress(0, text="Parsing sample resumes...")
            for idx, path in enumerate(sample_files):
                if path.suffix.lower() in {".pdf", ".docx", ".txt"}:
                    try:
                        parsed = parse_resume_file(path)
                        parsed_list.append(parsed)
                    except ResumeParseError as exc:
                        st.warning(f"Skipped {path.name}: {exc}")
                progress.progress(int(((idx + 1) / len(sample_files)) * 100), text=f"Parsed {path.name}")
            st.session_state["resumes"] = parsed_list
            st.session_state["screening_bundle"] = None
            st.success(f"Loaded and parsed {len(parsed_list)} sample resumes (PDF, DOCX, TXT).")

    if process_btn:
        if not uploaded_files:
            st.warning("Please choose at least one PDF, DOCX, or TXT file first.")
        else:
            existing = {r.resume_id: r for r in st.session_state.get("resumes", [])}
            progress = st.progress(0, text="Extracting text and parsing resumes...")
            errors = []
            added_count = 0
            for idx, uf in enumerate(uploaded_files):
                try:
                    raw_bytes = uf.read()
                    save_uploaded_resume(uf.name, raw_bytes)
                    parsed = parse_resume_bytes(uf.name, raw_bytes)
                    existing[parsed.resume_id] = parsed
                    added_count += 1
                except ResumeParseError as exc:
                    errors.append(f"{uf.name}: {exc}")
                except Exception as exc:
                    errors.append(f"{uf.name}: Unexpected error ({exc})")
                progress.progress(
                    int(((idx + 1) / len(uploaded_files)) * 100),
                    text=f"Processed {uf.name}",
                )
            st.session_state["resumes"] = list(existing.values())
            st.session_state["screening_bundle"] = None
            if added_count:
                st.success(f"Successfully parsed and saved {added_count} resume(s).")
            for err in errors:
                st.error(err)

    if run_after:
        run_pipeline_fn()

    resumes = st.session_state.get("resumes", [])
    if resumes:
        st.subheader(f"Parsed Resumes Inventory ({len(resumes)})")
        mask_enabled = st.session_state.get("mask_pii", True)
        rows = []
        for r in resumes:
            rows.append(
                {
                    "Resume ID": r.resume_id,
                    "Candidate Name": r.candidate_name,
                    "File": r.filename,
                    "Format": r.file_type,
                    "Email": mask_pii(r.email, "email") if mask_enabled else r.email,
                    "Phone": mask_pii(r.phone, "phone") if mask_enabled else r.phone,
                    "Exp (Yrs)": r.experience_years,
                    "Extracted Skills": ", ".join(r.skills[:6])
                    + (f" (+{len(r.skills) - 6})" if len(r.skills) > 6 else ""),
                    "Words": r.word_count,
                }
            )
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
    else:
        st.info("Upload resumes or click **Load Sample Resumes (8)** above to populate candidates.")
