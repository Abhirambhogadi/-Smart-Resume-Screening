"""Custom CSS styling for the Dark Blue, White, and Light Grey recruitment dashboard."""

import streamlit as st


def apply_custom_theme() -> None:
    """Inject modern enterprise dashboard styling."""
    st.markdown(
        """
        <style>
        /* Main app background */
        .stApp {
            background-color: #F4F6F9;
            color: #1E293B;
            font-family: "Inter", "Segoe UI", system-ui, -apple-system, sans-serif;
        }

        /* Sidebar dark blue theme */
        section[data-testid="stSidebar"] {
            background: linear-gradient(180deg, #0F2744 0%, #163459 100%);
            color: #FFFFFF;
            border-right: 1px solid #0B1D33;
        }
        section[data-testid="stSidebar"] * {
            color: #F8FAFC !important;
        }
        section[data-testid="stSidebar"] .stRadio > label {
            font-weight: 600;
            color: #CBD5E1 !important;
            font-size: 0.85rem;
            text-transform: uppercase;
            letter-spacing: 0.05em;
        }
        section[data-testid="stSidebar"] div[role="radiogroup"] label {
            padding: 0.45rem 0.75rem;
            border-radius: 8px;
            margin-bottom: 0.15rem;
            transition: background 0.15s ease;
        }
        section[data-testid="stSidebar"] div[role="radiogroup"] label:hover {
            background-color: rgba(255, 255, 255, 0.10);
        }

        /* Top banner */
        .app-header-banner {
            background: linear-gradient(135deg, #0F2744 0%, #1E3A5F 100%);
            color: #FFFFFF;
            padding: 1.35rem 1.75rem;
            border-radius: 12px;
            margin-bottom: 1.25rem;
            box-shadow: 0 4px 14px rgba(15, 39, 68, 0.14);
        }
        .app-header-banner h1 {
            margin: 0;
            font-size: 1.55rem;
            font-weight: 700;
            color: #FFFFFF;
        }
        .app-header-banner p {
            margin: 0.35rem 0 0 0;
            font-size: 0.92rem;
            color: #CBD5E1;
        }

        /* Dashboard KPI cards */
        .kpi-card {
            background-color: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-top: 4px solid #1E3A5F;
            border-radius: 10px;
            padding: 1rem 1.15rem;
            box-shadow: 0 2px 6px rgba(15, 39, 68, 0.05);
            height: 100%;
        }
        .kpi-label {
            font-size: 0.78rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.04em;
            color: #64748B;
            margin-bottom: 0.3rem;
        }
        .kpi-value {
            font-size: 1.65rem;
            font-weight: 700;
            color: #0F2744;
            line-height: 1.2;
        }
        .kpi-sub {
            font-size: 0.78rem;
            color: #475569;
            margin-top: 0.25rem;
        }

        /* Content cards */
        .panel-card {
            background-color: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 10px;
            padding: 1.15rem 1.25rem;
            box-shadow: 0 1px 4px rgba(15, 39, 68, 0.04);
            margin-bottom: 1rem;
        }
        .panel-card h3, .panel-card h4 {
            color: #0F2744;
            margin-top: 0;
        }

        /* Skill badges */
        .skill-pill {
            display: inline-block;
            padding: 0.22rem 0.6rem;
            margin: 0.15rem 0.2rem 0.15rem 0;
            border-radius: 999px;
            font-size: 0.78rem;
            font-weight: 600;
        }
        .pill-matched {
            background-color: #DCFCE7;
            color: #166534;
            border: 1px solid #BBF7D0;
        }
        .pill-missing {
            background-color: #FEE2E2;
            color: #991B1B;
            border: 1px solid #FECACA;
        }
        .pill-neutral {
            background-color: #EFF6FF;
            color: #1E3A5F;
            border: 1px solid #BFDBFE;
        }

        /* Primary buttons */
        .stButton > button[kind="primary"] {
            background-color: #0F2744;
            color: #FFFFFF;
            border: none;
            border-radius: 8px;
            font-weight: 600;
        }
        .stButton > button[kind="primary"]:hover {
            background-color: #1E3A5F;
        }

        /* Fairness notice */
        .fairness-banner {
            background-color: #EFF6FF;
            border-left: 4px solid #1E3A5F;
            padding: 0.75rem 1rem;
            border-radius: 6px;
            color: #1E293B;
            font-size: 0.86rem;
            margin: 0.6rem 0 1rem 0;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )
