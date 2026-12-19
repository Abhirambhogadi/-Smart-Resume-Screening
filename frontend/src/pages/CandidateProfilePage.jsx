import React, { useEffect, useState } from "react";
import { api } from "../api/client";
import EligibilityBadge from "../components/EligibilityBadge";
import FairnessBanner from "../components/FairnessBanner";
import KpiCard from "../components/KpiCard";
import PageBanner from "../components/PageBanner";
import SkillPills from "../components/SkillPills";
import { HUMAN_REVIEW_STATUSES, useWorkspace } from "../context/WorkspaceContext";

export default function CandidateProfilePage() {
  const {
    resumes,
    bundle,
    setBundle,
    maskPii,
    toggleMaskPii,
    selectedCandidateId,
    setSelectedCandidateId,
    showToast,
  } = useWorkspace();

  const ranked = bundle?.ranked_matches || [];
  const match =
    ranked.find((r) => r.resume_id === selectedCandidateId) || ranked[0];

  const [reviewStatus, setReviewStatus] = useState("Pending Review");
  const [reviewNotes, setReviewNotes] = useState("");
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (!match) return;
    setReviewStatus(match.human_review_status || "Pending Review");
    setReviewNotes(match.reviewer_notes || "");
  }, [match?.resume_id, match?.human_review_status, match?.reviewer_notes]);

  if (!bundle || !ranked.length) {
    return (
      <>
        <PageBanner
          title="Candidate Profile & Recruiter Review"
          subtitle="Detailed candidate inspection with education, skills, experience, projects, match scores, and human review override."
        />
        <div className="card">
          <p className="muted-caption">
            Run the screening pipeline first to inspect individual candidate profiles.
          </p>
        </div>
      </>
    );
  }

  const resume = resumes.find((r) => r.resume_id === match.resume_id) || {};
  const pred = bundle.classifications?.[match.resume_id];
  const clusterAssign = (bundle.clustering?.assignments || []).find(
    (a) => a.resume_id === match.resume_id
  );

  const handleSaveDecision = async () => {
    setSaving(true);
    try {
      const cleanNotes = reviewNotes.trim();
      await api.updateCandidateReview(match.resume_id, {
        status: reviewStatus,
        notes: cleanNotes,
      });
      setBundle((prev) => {
        if (!prev) return prev;
        return {
          ...prev,
          ranked_matches: prev.ranked_matches.map((item) =>
            item.resume_id === match.resume_id
              ? {
                  ...item,
                  human_review_status: reviewStatus,
                  reviewer_notes: cleanNotes,
                }
              : item
          ),
        };
      });
      showToast(
        `Saved decision '${reviewStatus}' for ${
          resume.candidate_name || match.candidate_name
        }.`
      );
    } catch (err) {
      showToast(err.message, true);
    } finally {
      setSaving(false);
    }
  };

  return (
    <>
      <PageBanner
        title="Candidate Profile & Recruiter Review"
        subtitle="Detailed candidate inspection with education, skills, experience, projects, match scores, and human review override."
      />
      <FairnessBanner />

      <div className="card">
        <div className="form-grid" style={{ alignItems: "center" }}>
          <div>
            <label className="field-label" htmlFor="profile-cand-select">
              Select Candidate
            </label>
            <select
              id="profile-cand-select"
              value={match.resume_id}
              onChange={(e) => setSelectedCandidateId(e.target.value)}
            >
              {ranked.map((r) => (
                <option key={r.resume_id} value={r.resume_id}>
                  Rank #{r.rank} — {r.candidate_name} (
                  {r.similarity_score_pct.toFixed(1)}%)
                </option>
              ))}
            </select>
          </div>
          <label className="toggle-row">
            <input
              type="checkbox"
              checked={!maskPii}
              onChange={(e) => toggleMaskPii(!e.target.checked)}
            />
            <span>Reveal Full Contact Details for Outreach</span>
          </label>
        </div>
      </div>

      <div className="kpi-grid kpi-grid-4">
        <KpiCard label="Rank" value={`#${match.rank} / ${ranked.length}`} />
        <KpiCard
          label="Job-Match Score"
          value={`${(match.job_match_score_pct ?? match.similarity_score_pct).toFixed(1)}%`}
          subtext={`Cosine Sim: ${match.similarity_score_pct.toFixed(1)}%`}
        />
        <KpiCard
          label="Resume Quality"
          value={`${(match.resume_quality_pct ?? 0).toFixed(0)} / 100`}
          subtext={match.quality_grade || "General structure"}
        />
        <KpiCard
          label="Predicted Category"
          value={pred ? pred.predicted_category : "N/A"}
        />
      </div>

      <div className="grid-2">
        <div className="card">
          <h3>{resume.candidate_name || match.candidate_name}</h3>
          <p className="muted-caption">
            Resume ID: <code>{match.resume_id}</code> | Source File:{" "}
            <code>{resume.filename || match.filename}</code>
          </p>
          <p>
            <strong>Email:</strong> {resume.email || "Not Provided"} &bull;{" "}
            <strong>Phone:</strong> {resume.phone || "Not Provided"}
          </p>
          <p>
            <strong>Experience:</strong> {(resume.experience_years || 0).toFixed(1)}{" "}
            years &bull; <strong>Cluster:</strong>{" "}
            {clusterAssign ? clusterAssign.cluster_label : "N/A"}
          </p>

          <p>
            <strong>Education Details:</strong>
          </p>
          {(resume.education?.length
            ? resume.education
            : ["No education lines detected"]
          ).map((e, idx) => (
            <p key={idx} className="bullet-line">
              &bull; {e}
            </p>
          ))}

          <p>
            <strong>Work Experience &amp; Internships:</strong>
          </p>
          {(resume.experience_summary?.length
            ? resume.experience_summary
            : ["Check raw text for experience narrative"]
          ).map((e, idx) => (
            <p key={idx} className="bullet-line">
              &bull; {e}
            </p>
          ))}

          <p>
            <strong>Projects:</strong>
          </p>
          {(resume.projects?.length
            ? resume.projects
            : ["No projects section explicitly detected"]
          ).map((p, idx) => (
            <p key={idx} className="bullet-line">
              &bull; {p}
            </p>
          ))}

          <p>
            <strong>Certifications:</strong>
          </p>
          {(resume.certifications?.length
            ? resume.certifications
            : ["No certifications explicitly detected"]
          ).map((c, idx) => (
            <p key={idx} className="bullet-line">
              &bull; {c}
            </p>
          ))}
        </div>

        <div>
          <div className="card">
            <div className="card-header-row">
              <h3>Skills, Eligibility &amp; Screening Recommendation</h3>
              <EligibilityBadge status={match.eligibility_status} />
            </div>
            {(match.eligibility_reasons || []).map((r, i) => (
              <p key={i} className="muted-caption">
                &bull; {r}
              </p>
            ))}
            <p>
              <strong>Matched Required Skills:</strong>
            </p>
            <SkillPills
              items={match.matched_skills}
              variant="matched"
              emptyText="None matched"
            />
            <p>
              <strong>Missing Required Skills:</strong>
            </p>
            <SkillPills
              items={match.missing_skills}
              variant="missing"
              emptyText="No missing skills"
            />
            <p>
              <strong>All Extracted Technical Skills:</strong>
            </p>
            <SkillPills items={resume.skills || []} variant="neutral" />

            <hr className="divider" />
            <p>
              <strong>AI Advisory Indication:</strong> {match.ai_advisory_label}
            </p>
            <p>
              <strong>Experience Comparison:</strong> {match.experience_gap_note}
            </p>
            <p>
              <strong>Qualification Check:</strong> {match.qualification_match_note}
            </p>
          </div>

          <div className="card">
            <h3>Recruiter Manual Review &amp; Override</h3>
            <label className="field-label" htmlFor="review-status-select">
              Shortlist Decision (Human Override)
            </label>
            <select
              id="review-status-select"
              value={reviewStatus}
              onChange={(e) => setReviewStatus(e.target.value)}
            >
              {HUMAN_REVIEW_STATUSES.map((st) => (
                <option key={st} value={st}>
                  {st}
                </option>
              ))}
            </select>

            <label
              className="field-label"
              htmlFor="review-notes-area"
              style={{ marginTop: "0.65rem" }}
            >
              Recruiter Review Notes
            </label>
            <textarea
              id="review-notes-area"
              value={reviewNotes}
              onChange={(e) => setReviewNotes(e.target.value)}
              placeholder="Record interview notes, portfolio review, or override rationale..."
              style={{ minHeight: "95px" }}
            />

            <div className="btn-row">
              <button
                type="button"
                className="btn btn-primary btn-full"
                disabled={saving}
                onClick={handleSaveDecision}
              >
                {saving ? "Saving Decision..." : "Save Recruiter Decision"}
              </button>
            </div>
          </div>
        </div>
      </div>
    </>
  );
}
