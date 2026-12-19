import React, { useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api/client";
import AuthChartImage from "../components/AuthChartImage";
import EligibilityBadge from "../components/EligibilityBadge";
import FairnessBanner from "../components/FairnessBanner";
import PageBanner from "../components/PageBanner";
import { HUMAN_REVIEW_STATUSES, useWorkspace } from "../context/WorkspaceContext";

const ELIGIBILITY_OPTIONS = ["ELIGIBLE", "NEEDS MANUAL REVIEW", "NOT ELIGIBLE"];

export default function CandidateRankingPage() {
  const navigate = useNavigate();
  const {
    bundle,
    maskPii,
    chartVersion,
    setSelectedCandidateId,
    quickReviewCandidate,
    showToast,
  } = useWorkspace();
  const [minScore, setMinScore] = useState(0);
  const [selectedEligibilities, setSelectedEligibilities] = useState([]);
  const [selectedStatuses, setSelectedStatuses] = useState([]);
  const [searchTerm, setSearchTerm] = useState("");
  const [downloading, setDownloading] = useState(false);

  const ranked = bundle?.ranked_matches || [];

  const filtered = useMemo(() => {
    const q = searchTerm.trim().toLowerCase();
    return ranked.filter((r) => {
      const scoreVal = r.job_match_score_pct ?? r.similarity_score_pct;
      if (scoreVal < minScore && r.similarity_score_pct < minScore) return false;
      if (
        selectedEligibilities.length > 0 &&
        !selectedEligibilities.includes(r.eligibility_status)
      ) {
        return false;
      }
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
  }, [ranked, minScore, selectedEligibilities, selectedStatuses, searchTerm]);

  if (!bundle) {
    return (
      <>
        <PageBanner
          title="Candidate Ranking & Shortlisting"
          subtitle="Rank multiple resumes against the selected job, filter by eligibility & score, and record Shortlist / Reject / Review decisions."
        />
        <div className="card">
          <p className="muted-caption">
            Run the screening pipeline first to compute dynamic candidate rankings and eligibility results.
          </p>
        </div>
      </>
    );
  }

  const toggleItem = (list, setter, value) => {
    setter(list.includes(value) ? list.filter((item) => item !== value) : [...list, value]);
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
        title="Candidate Ranking & Shortlisting"
        subtitle="Candidates ranked descending by matching score with eligibility badges and instant Shortlist, Review, and Reject actions."
      />
      <FairnessBanner />

      <div className="card">
        <div className="form-grid">
          <div>
            <label className="field-label" htmlFor="min-sim-slider">
              Filter by Minimum Score (%): <strong>{minScore}%</strong>
            </label>
            <input
              id="min-sim-slider"
              type="range"
              min="0"
              max="100"
              step="1"
              value={minScore}
              onChange={(e) => setMinScore(Number(e.target.value))}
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
          <span className="field-label">Filter by Job Eligibility:</span>
          <div className="chip-filter-row">
            {ELIGIBILITY_OPTIONS.map((el) => {
              const active = selectedEligibilities.includes(el);
              return (
                <button
                  key={el}
                  type="button"
                  className={`filter-chip ${active ? "active" : ""}`}
                  onClick={() =>
                    toggleItem(selectedEligibilities, setSelectedEligibilities, el)
                  }
                >
                  {el}
                </button>
              );
            })}
            {selectedEligibilities.length > 0 ? (
              <button
                type="button"
                className="filter-chip"
                onClick={() => setSelectedEligibilities([])}
              >
                Reset Eligibility
              </button>
            ) : null}
          </div>
        </div>

        <div style={{ marginTop: "0.75rem" }}>
          <span className="field-label">Filter by Recruiter Decision:</span>
          <div className="chip-filter-row">
            {HUMAN_REVIEW_STATUSES.map((st) => {
              const active = selectedStatuses.includes(st);
              return (
                <button
                  key={st}
                  type="button"
                  className={`filter-chip ${active ? "active" : ""}`}
                  onClick={() => toggleItem(selectedStatuses, setSelectedStatuses, st)}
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
          <h3>Resume Matching &amp; Shortlisting ({filtered.length})</h3>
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
                  <th>Resume Score</th>
                  <th>Eligibility</th>
                  <th>Matched Skills</th>
                  <th>Decision Status</th>
                  <th>Recruiter Actions</th>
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
                  const matchScore = r.job_match_score_pct ?? r.similarity_score_pct;
                  return (
                    <tr key={r.resume_id}>
                      <td>
                        <strong>#{r.rank}</strong>
                      </td>
                      <td>
                        <strong>{r.candidate_name}</strong>
                        <div className="muted-caption">
                          Sim: {r.similarity_score_pct.toFixed(1)}%
                        </div>
                      </td>
                      <td>
                        <strong>{matchScore.toFixed(1)}%</strong>
                      </td>
                      <td>
                        <EligibilityBadge status={r.eligibility_status} />
                      </td>
                      <td>{skillsSummary}</td>
                      <td>{r.human_review_status}</td>
                      <td>
                        <div style={{ display: "flex", flexWrap: "wrap", gap: "0.35rem" }}>
                          <button
                            type="button"
                            className="btn btn-sm btn-success-outline"
                            onClick={() =>
                              quickReviewCandidate(r.resume_id, "Shortlisted (Human Verified)")
                            }
                          >
                            Shortlist
                          </button>
                          <button
                            type="button"
                            className="btn btn-sm btn-outline"
                            onClick={() =>
                              quickReviewCandidate(r.resume_id, "Hold / Further Interview")
                            }
                          >
                            Review
                          </button>
                          <button
                            type="button"
                            className="btn btn-sm btn-danger-outline"
                            onClick={() =>
                              quickReviewCandidate(r.resume_id, "Not Selected (Human Reviewed)")
                            }
                          >
                            Reject
                          </button>
                          <button
                            type="button"
                            className="btn btn-sm btn-outline"
                            onClick={() => {
                              setSelectedCandidateId(r.resume_id);
                              navigate("/profile");
                            }}
                          >
                            Profile
                          </button>
                        </div>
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
