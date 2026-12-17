"""Module 7: K-Means Resume Clustering and Cluster Visualization Helpers."""

from __future__ import annotations

from dataclasses import dataclass, field

import matplotlib.figure
import matplotlib.pyplot as plt
import numpy as np
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from sklearn.metrics import silhouette_score


@dataclass
class ClusterAssignment:
    """Cluster assignment and 2D coordinates for one candidate resume."""

    resume_id: str
    candidate_name: str
    cluster_id: int
    cluster_label: str
    x_coord: float
    y_coord: float


@dataclass
class ClusterSummary:
    """Descriptive summary of a K-Means cluster."""

    cluster_id: int
    cluster_label: str
    size: int
    top_keywords: list[str]
    members: list[str]


@dataclass
class ClusteringResult:
    """Complete output of K-Means clustering on candidate resumes."""

    requested_k: int
    effective_k: int
    inertia: float
    silhouette_score: float | None
    assignments: list[ClusterAssignment] = field(default_factory=list)
    summaries: list[ClusterSummary] = field(default_factory=list)
    note: str = ""


def cluster_resumes(
    resume_ids: list[str],
    candidate_names: list[str],
    tfidf_matrix,
    feature_names: np.ndarray,
    requested_k: int = 3,
) -> ClusteringResult:
    """
    Cluster resume vectors (rows 1..N of tfidf_matrix) using K-Means.
    Row 0 of tfidf_matrix is the job description and is excluded from clustering.
    """
    resume_vectors = tfidf_matrix[1:]
    n_resumes = resume_vectors.shape[0]
    if n_resumes == 0:
        raise ValueError("No resumes available for clustering.")

    if n_resumes == 1:
        return ClusteringResult(
            requested_k=requested_k,
            effective_k=1,
            inertia=0.0,
            silhouette_score=None,
            assignments=[
                ClusterAssignment(
                    resume_id=resume_ids[0],
                    candidate_name=candidate_names[0],
                    cluster_id=0,
                    cluster_label="Cluster 1",
                    x_coord=0.0,
                    y_coord=0.0,
                )
            ],
            summaries=[
                ClusterSummary(
                    cluster_id=0,
                    cluster_label="Cluster 1",
                    size=1,
                    top_keywords=[],
                    members=[candidate_names[0]],
                )
            ],
            note="Only 1 resume provided; at least 2 resumes are needed for multi-cluster grouping.",
        )

    effective_k = max(2, min(requested_k, n_resumes))
    note = ""
    if effective_k != requested_k:
        note = f"Adjusted number of clusters from {requested_k} to {effective_k} based on {n_resumes} resumes."

    kmeans = KMeans(n_clusters=effective_k, random_state=42, n_init=10)
    labels = kmeans.fit_predict(resume_vectors)

    dense_vectors = resume_vectors.toarray()
    sil_score: float | None = None
    if 2 <= effective_k < n_resumes:
        try:
            sil_score = round(float(silhouette_score(dense_vectors, labels)), 4)
        except Exception:
            sil_score = None

    # 2D projection via PCA for Matplotlib visualization
    n_components = min(2, dense_vectors.shape[0], dense_vectors.shape[1])
    if n_components >= 2:
        coords = PCA(n_components=2, random_state=42).fit_transform(dense_vectors)
    else:
        coords = np.column_stack([dense_vectors[:, 0], np.zeros(n_resumes)])

    # Extract top centroid terms per cluster
    summaries: list[ClusterSummary] = []
    cluster_names_map: dict[int, str] = {}
    centroids = kmeans.cluster_centers_

    for c_id in range(effective_k):
        top_idx = np.argsort(centroids[c_id])[::-1][:5]
        top_terms = [
            str(feature_names[i])
            for i in top_idx
            if i < len(feature_names) and centroids[c_id][i] > 0
        ]
        members = [candidate_names[i] for i, lbl in enumerate(labels) if lbl == c_id]
        label_suffix = f" ({', '.join(top_terms[:2])})" if top_terms else ""
        label_text = f"Cluster {c_id + 1}{label_suffix}"
        cluster_names_map[c_id] = label_text
        summaries.append(
            ClusterSummary(
                cluster_id=c_id,
                cluster_label=label_text,
                size=len(members),
                top_keywords=top_terms,
                members=members,
            )
        )

    assignments = [
        ClusterAssignment(
            resume_id=resume_ids[i],
            candidate_name=candidate_names[i],
            cluster_id=int(labels[i]),
            cluster_label=cluster_names_map[int(labels[i])],
            x_coord=round(float(coords[i, 0]), 4),
            y_coord=round(float(coords[i, 1]), 4),
        )
        for i in range(n_resumes)
    ]

    return ClusteringResult(
        requested_k=requested_k,
        effective_k=effective_k,
        inertia=round(float(kmeans.inertia_), 4),
        silhouette_score=sil_score,
        assignments=assignments,
        summaries=summaries,
        note=note,
    )


def create_cluster_figure(result: ClusteringResult) -> matplotlib.figure.Figure:
    """Create a Matplotlib 2D scatter plot of K-Means resume clusters."""
    fig, ax = plt.subplots(figsize=(8.5, 5.0), dpi=120)
    palette = ["#1E3A5F", "#2563EB", "#0D9488", "#D97706", "#7C3AED", "#DC2626"]

    cluster_ids = sorted({a.cluster_id for a in result.assignments})
    for c_id in cluster_ids:
        pts = [a for a in result.assignments if a.cluster_id == c_id]
        xs = [p.x_coord for p in pts]
        ys = [p.y_coord for p in pts]
        color = palette[c_id % len(palette)]
        label = pts[0].cluster_label if pts else f"Cluster {c_id + 1}"
        ax.scatter(xs, ys, s=140, color=color, alpha=0.88, edgecolors="#FFFFFF", linewidth=1.5, label=label)
        for p in pts:
            ax.annotate(
                p.candidate_name,
                (p.x_coord, p.y_coord),
                textcoords="offset points",
                xytext=(6, 6),
                fontsize=8.5,
                color="#1E293B",
                fontweight="medium",
            )

    ax.set_title("K-Means Resume Clusters (PCA 2D Projection of TF-IDF Vectors)", fontsize=12, fontweight="bold", color="#0F2744", pad=12)
    ax.set_xlabel("Principal Component 1", fontsize=10, color="#334155")
    ax.set_ylabel("Principal Component 2", fontsize=10, color="#334155")
    ax.grid(True, linestyle="--", alpha=0.35, color="#94A3B8")
    ax.set_facecolor("#F8FAFC")
    fig.patch.set_facecolor("#FFFFFF")
    ax.legend(loc="best", frameon=True, facecolor="#FFFFFF", edgecolor="#CBD5E1", fontsize=8.5)
    fig.tight_layout()
    return fig
