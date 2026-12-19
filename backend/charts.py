"""Thread-safe server-side Matplotlib/Seaborn PNG rendering for cross-device charts."""

from __future__ import annotations

import io
import threading

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import seaborn as sns

_PLOT_LOCK = threading.Lock()


def _fig_to_png_bytes(fig: plt.Figure) -> bytes:
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=130, bbox_inches="tight")
    plt.close(fig)
    buf.seek(0)
    return buf.read()


def render_ranking_chart_png(ranked_matches: list[dict]) -> bytes:
    with _PLOT_LOCK:
        fig, ax = plt.subplots(figsize=(7.6, max(3.6, len(ranked_matches) * 0.45)), dpi=125)
        if not ranked_matches:
            ax.text(0.5, 0.5, "No screening data available", ha="center", va="center")
            ax.axis("off")
            return _fig_to_png_bytes(fig)

        ordered = list(reversed(ranked_matches[:12]))
        names = [f"#{r['rank']} {r['candidate_name']}" for r in ordered]
        sims = [r["similarity_score_pct"] for r in ordered]
        skills = [r["skill_match_pct"] for r in ordered]
        y = np.arange(len(names))
        h = 0.38

        ax.barh(y + h / 2, sims, height=h, label="Cosine Similarity %", color="#0F2744")
        ax.barh(y - h / 2, skills, height=h, label="Skill Match %", color="#2563EB")
        ax.set_yticks(y)
        ax.set_yticklabels(names, fontsize=9)
        ax.set_xlim(0, 108)
        ax.set_xlabel("Percentage (%)", fontsize=9.5)
        ax.set_title("Candidate Similarity vs Skill Match", color="#0F2744", fontweight="bold", pad=10)
        ax.legend(loc="lower right", fontsize=8.5)
        ax.grid(axis="x", linestyle="--", alpha=0.35)
        fig.tight_layout()
        return _fig_to_png_bytes(fig)


def render_category_distribution_png(classifications: dict[str, dict]) -> bytes:
    with _PLOT_LOCK:
        counts: dict[str, int] = {}
        for pred in classifications.values():
            cat = pred.get("predicted_category", "Unknown")
            counts[cat] = counts.get(cat, 0) + 1

        fig, ax = plt.subplots(figsize=(6.8, 3.8), dpi=125)
        if not counts:
            ax.text(0.5, 0.5, "No classification data available", ha="center", va="center")
            ax.axis("off")
            return _fig_to_png_bytes(fig)

        cats = list(counts.keys())
        vals = list(counts.values())
        sns.barplot(x=vals, y=cats, ax=ax, color="#1E3A5F")
        ax.set_xlabel("Number of Resumes", fontsize=9.5)
        ax.set_ylabel("")
        ax.xaxis.get_major_locator().set_params(integer=True)
        ax.set_title("Predicted Resume Category Distribution", color="#0F2744", fontweight="bold", pad=10)
        ax.grid(axis="x", linestyle="--", alpha=0.35)
        fig.tight_layout()
        return _fig_to_png_bytes(fig)


def render_skill_gap_matrix_png(required_skills: list[str], ranked_matches: list[dict]) -> bytes:
    with _PLOT_LOCK:
        skills = required_skills[:16]
        if not skills or not ranked_matches:
            fig, ax = plt.subplots(figsize=(6.5, 3.2), dpi=125)
            ax.text(0.5, 0.5, "No skill matrix available", ha="center", va="center")
            ax.axis("off")
            return _fig_to_png_bytes(fig)

        matrix_data = []
        for r in ranked_matches:
            matched_set = set(r.get("matched_skills", []))
            matrix_data.append([1 if s in matched_set else 0 for s in skills])

        arr = np.array(matrix_data)
        fig, ax = plt.subplots(
            figsize=(min(11, max(6.5, len(skills) * 0.65)), max(3.5, len(ranked_matches) * 0.55)),
            dpi=125,
        )
        cmap = plt.matplotlib.colors.ListedColormap(["#FEE2E2", "#15803D"])
        ax.imshow(arr, cmap=cmap, aspect="auto", vmin=0, vmax=1)
        ax.set_xticks(np.arange(len(skills)))
        ax.set_xticklabels(skills, rotation=32, ha="right", fontsize=8.5)
        ax.set_yticks(np.arange(len(ranked_matches)))
        ax.set_yticklabels([r["candidate_name"] for r in ranked_matches], fontsize=8.5)
        for i in range(arr.shape[0]):
            for j in range(arr.shape[1]):
                ax.text(
                    j,
                    i,
                    "Y" if arr[i, j] == 1 else "N",
                    ha="center",
                    va="center",
                    color="#FFFFFF" if arr[i, j] == 1 else "#991B1B",
                    fontsize=8.5,
                    fontweight="bold",
                )
        ax.set_title("Skill Gap Coverage Matrix (Green = Matched, Red = Missing)", color="#0F2744", fontweight="bold", pad=10)
        fig.tight_layout()
        return _fig_to_png_bytes(fig)


def render_confusion_matrix_png(evaluation: dict) -> bytes:
    with _PLOT_LOCK:
        classes = evaluation.get("classes", [])
        cm = np.array(evaluation.get("confusion_matrix", []))
        fig, ax = plt.subplots(figsize=(6.4, 4.8), dpi=125)
        if cm.size == 0 or not classes:
            ax.text(0.5, 0.5, "No evaluation matrix available", ha="center", va="center")
            ax.axis("off")
            return _fig_to_png_bytes(fig)

        short_labels = [c.split("&")[0].strip() for c in classes]
        sns.heatmap(
            cm,
            annot=True,
            fmt="d",
            cmap="Blues",
            xticklabels=short_labels,
            yticklabels=short_labels,
            ax=ax,
        )
        ax.set_xlabel("Predicted Category")
        ax.set_ylabel("Actual Category")
        ax.set_title(
            f"Logistic Regression Confusion Matrix (CV Acc: {evaluation.get('cv_accuracy_mean', 0):.2f}%)",
            color="#0F2744",
            fontweight="bold",
            pad=10,
        )
        plt.xticks(rotation=25, ha="right", fontsize=8)
        plt.yticks(rotation=0, fontsize=8)
        fig.tight_layout()
        return _fig_to_png_bytes(fig)


def render_clusters_png(clustering: dict) -> bytes:
    with _PLOT_LOCK:
        assignments = clustering.get("assignments", [])
        fig, ax = plt.subplots(figsize=(7.6, 4.6), dpi=125)
        if not assignments:
            ax.text(0.5, 0.5, "No cluster assignments available", ha="center", va="center")
            ax.axis("off")
            return _fig_to_png_bytes(fig)

        palette = ["#1E3A5F", "#2563EB", "#0D9488", "#D97706", "#7C3AED", "#DC2626"]
        cluster_ids = sorted({a["cluster_id"] for a in assignments})
        for c_id in cluster_ids:
            pts = [a for a in assignments if a["cluster_id"] == c_id]
            xs = [p["x_coord"] for p in pts]
            ys = [p["y_coord"] for p in pts]
            color = palette[c_id % len(palette)]
            label = pts[0]["cluster_label"] if pts else f"Cluster {c_id + 1}"
            ax.scatter(xs, ys, s=130, color=color, alpha=0.88, edgecolors="#FFFFFF", linewidth=1.5, label=label)
            for p in pts:
                ax.annotate(
                    p["candidate_name"],
                    (p["x_coord"], p["y_coord"]),
                    textcoords="offset points",
                    xytext=(6, 6),
                    fontsize=8.5,
                    color="#1E293B",
                )

        ax.set_title("K-Means Resume Clusters (PCA 2D Projection)", fontsize=11.5, fontweight="bold", color="#0F2744", pad=10)
        ax.set_xlabel("Principal Component 1", fontsize=9.5, color="#334155")
        ax.set_ylabel("Principal Component 2", fontsize=9.5, color="#334155")
        ax.grid(True, linestyle="--", alpha=0.35, color="#94A3B8")
        ax.set_facecolor("#F8FAFC")
        ax.legend(loc="best", frameon=True, facecolor="#FFFFFF", edgecolor="#CBD5E1", fontsize=8.5)
        fig.tight_layout()
        return _fig_to_png_bytes(fig)


def render_eligibility_chart_png(ranked_matches: list[dict]) -> bytes:
    with _PLOT_LOCK:
        fig, ax = plt.subplots(figsize=(6.8, 3.6), dpi=125)
        if not ranked_matches:
            ax.text(0.5, 0.5, "No eligibility evaluation available", ha="center", va="center")
            ax.axis("off")
            return _fig_to_png_bytes(fig)

        order = ["ELIGIBLE", "NEEDS MANUAL REVIEW", "NOT ELIGIBLE"]
        colors = ["#15803D", "#B45309", "#B91C1C"]
        counts = [
            sum(1 for r in ranked_matches if r.get("eligibility_status") == label)
            for label in order
        ]
        y = np.arange(len(order))
        bars = ax.barh(y, counts, color=colors, height=0.52)
        for bar, val in zip(bars, counts):
            ax.text(
                bar.get_width() + 0.15,
                bar.get_y() + bar.get_height() / 2,
                str(val),
                va="center",
                fontsize=9.5,
                fontweight="bold",
                color="#0F2744",
            )
        ax.set_yticks(y)
        ax.set_yticklabels(order, fontsize=9)
        ax.set_xlim(0, max(counts + [2]) + 1.5)
        ax.xaxis.get_major_locator().set_params(integer=True)
        ax.set_xlabel("Number of Candidates", fontsize=9.5)
        ax.set_title("Candidate Job Eligibility Breakdown", color="#0F2744", fontweight="bold", pad=10)
        ax.grid(axis="x", linestyle="--", alpha=0.35)
        fig.tight_layout()
        return _fig_to_png_bytes(fig)
