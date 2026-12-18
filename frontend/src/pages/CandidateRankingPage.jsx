import React, { useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api/client";
import AuthChartImage from "../components/AuthChartImage";
import FairnessBanner from "../components/FairnessBanner";
import PageBanner from "../components/PageBanner";
import { HUMAN_REVIEW_STATUSES, useWorkspace } from "../context/WorkspaceContext";

export default function CandidateRankingPage() {
  const navigate = useNavigate();
  const { bundle, maskPii, chartVersion, setSelectedCandidateId, showToast } =
    useWorkspace();
  const [minSim, setMinSim] = useState(0);
  const [selectedStatuses, setSelectedStatuses] = useState([]);
  const [searchTerm, setSearchTerm] = useState("");
  const [downloading, setDownloading] = useState(false);

  const ranked = bundle?.ranked_matches || [];

  const filtered = useMemo(() => {
    const q = searchTerm.trim().toLowerCase();
    return ranked.filter((r) => {
      if (r.similarity_score_pct < minSim) return false;
      if (
        selectedStatuses.length > 0 &&
        !selectedStatuses.includes(r.human_review_status)
      ) {
        return false;
      }
      if (
        q &&
        !r.candidate_name.toLowerCase().includes(q) &&
        !r.matched_skills.some((s) => s.toLowerCase().includes(q))
      ) {
        return false;
      }
      return true;
    });
  }, [ranked, minSim, selectedStatuses, searchTerm]);

  if (!bundle) {
    return (
      <>
        <PageBanner
          title="Candidate Ranking & Cosine Similarity"
          subtitle="Candidates ranked in descending order based on TF-IDF cosine similarity against the active job description."
        />
        <div className="card">
          <p className="muted-caption">
            Run the screening pipeline first to compute dynamic candidate rankings.
          </p>
        </div>
      </>
    );
  }

  const toggleStatus = (status) => {
    setSelectedStatuses((prev) =>
      prev.includes(status) ? prev.filter((s) => s !== status) : [...prev, status]
    );
  };

  const handleDownloadCsv = async () => {
    setDownloading(true);
    try {
      await api.downloadRankingCsv(!maskPii);
    } catch (err) {
      showToast(err.message, true);
    } finally {
      setDownloading(false);
    }
  };

  return (
    <>
      <PageBanner
        title="Candidate Ranking & Cosine Similarity"
        subtitle="Candidates ranked in descending order based on TF-IDF cosine similarity against the active job description."
      />
      <FairnessBanner />

      <div className="card">
        <div className="form-grid">
          <div>
            <label className="field-label" htmlFor="min-sim-slider">
              Filter by Minimum Similarity Score (%): <strong>{minSim}%</strong>
            </label>
            <input
              id="min-sim-slider"
              type="range"
              min="0"
              max="100"
              step="1"
              value={minSim}
              onChange={(e) => setMinSim(Number(e.target.value))}
            />
          </div>
          <div>
            <label className="field-label" htmlFor="rank-search">
              Search Candidate or Matched Skill
            </label>
            <input
              id="rank-search"
              type="text"
              placeholder="e.g., Aarav, python, tf-idf..."
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
            />
          </div>
        </div>

        <div style={{ marginTop: "0.75rem" }}>
          <span className="field-label">Filter by Human Review Status:</span>
          <div className="chip-filter-row">
            {HUMAN_REVIEW_STATUSES.map((st) => {
              const active = selectedStatuses.includes(st);
              return (
                <button
                  key={st}
                  type="button"
                  className={`filter-chip ${active ? "active" : ""}`}
                  onClick={() => toggleStatus(st)}
                >
                  {st}
                </button>
              );
            })}
            {selectedStatuses.length > 0 ? (
              <button
                type="button"
                className="filter-chip"
                onClick={() => setSelectedStatuses([])}
              >
                Reset Status Filter
              </button>
            ) : null}
          </div>
        </div>
      </div>

      <div className="card">
        <div className="card-header-row">
          <h3>Resume Matching Results ({filtered.length})</h3>
          <button
            type="button"
            className="btn btn-outline"
            disabled={downloading}
            onClick={handleDownloadCsv}
          >
            {downloading ? "Exporting..." : "Download Ranking Report (CSV)"}
          </button>
        </div>

        {filtered.length ? (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Rank</th>
                  <th>Candidate</th>
                  <th>Skills Match</th>
                  <th>Similarity Score</th>
                  <th>Skill Match %</th>
                  <th>Status</th>
                  <th>Action</th>
                </tr>
              </thead>
              <tbody>
                {filtered.map((r) => {
                  const skillsSummary = r.matched_skills.length
                    ? r.matched_skills.slice(0, 5).join(", ") +
                      (r.matched_skills.length > 5
                        ? ` (+${r.matched_skills.length - 5} more)`
                        : "")
                    : "No direct skill matches";
                  const statusLabel =
                    r.human_review_status !== "Pending Review"
                      ? r.human_review_status
                      : `Review (${r.ai_advisory_label})`;
                  return (
                    <tr key={r.resume_id}>
                      <td>
                        <strong>#{r.rank}</strong>
                      </td>
                      <td>
                        <strong>{r.candidate_name}</strong>
                      </td>
                      <td>{skillsSummary}</td>
                      <td>
                        <strong>{r.similarity_score_pct.toFixed(2)}%</strong>
                      </td>
                      <td>{r.skill_match_pct.toFixed(1)}%</td>
                      <td>{statusLabel}</td>
                      <td>
                        <button
                          type="button"
                          className="btn btn-sm btn-outline"
                          onClick={() => {
                            setSelectedCandidateId(r.resume_id);
                            navigate("/profile");
                          }}
                        >
                          Open Profile
                        </button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        ) : (
          <div className="alert alert-warning">
            No candidates match the current filter criteria.
          </div>
        )}
      </div>

      <div className="card">
        <h3>Similarity Score Comparison</h3>
        <AuthChartImage
          chartType="ranking"
          version={chartVersion}
          alt="Candidate similarity score comparison"
        />
      </div>
    </>
  );
}
