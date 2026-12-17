"""Reusable Streamlit UI components for cards, badges, headers, and fairness notices."""

from __future__ import annotations

import html
import streamlit as st


def render_page_header(title: str, subtitle: str) -> None:
    """Render the dark-blue gradient header banner at the top of each page."""
    st.markdown(
        f"""
        <div class="app-header-banner">
            <h1>{html.escape(title)}</h1>
            <p>{html.escape(subtitle)}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_kpi_card(label: str, value: str, subtext: str = "") -> None:
    """Render a white dashboard metric card with dark-blue accent border."""
    st.markdown(
        f"""
        <div class="kpi-card">
            <div class="kpi-label">{html.escape(label)}</div>
            <div class="kpi-value">{html.escape(value)}</div>
            <div class="kpi-sub">{html.escape(subtext)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_skill_pills(skills: list[str], variant: str = "neutral", empty_text: str = "None") -> None:
    """Render skills as styled pill badges (matched, missing, or neutral)."""
    if not skills:
        st.caption(empty_text)
        return
    cls = {
        "matched": "pill-matched",
        "missing": "pill-missing",
        "neutral": "pill-neutral",
    }.get(variant, "pill-neutral")
    pills_html = "".join(
        f'<span class="skill-pill {cls}">{html.escape(skill)}</span>' for skill in skills
    )
    st.markdown(pills_html, unsafe_allow_html=True)


def render_fairness_notice() -> None:
    """Display human-in-the-loop fairness reminder (no automatic rejections)."""
    st.markdown(
        """
        <div class="fairness-banner">
            <strong>Human-in-the-Loop &amp; Fairness Guardrail:</strong>
            Similarity scores and ML predictions are decision-support indicators only.
            No candidate is automatically rejected based solely on AI scores; recruiters
            review and finalize all shortlisting decisions on the <em>Candidate Profile</em> page.
        </div>
        """,
        unsafe_allow_html=True,
    )
