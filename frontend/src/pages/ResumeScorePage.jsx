import React, { useEffect, useState } from "react";
import { api } from "../api/client";
import KpiCard from "../components/KpiCard";
import PageBanner from "../components/PageBanner";
import { useWorkspace } from "../context/WorkspaceContext";

export default function ResumeScorePage() {
  const { resumes, jobs, activeJobId, selectedResumeId, setSelectedResumeId, showToast } =
    useWorkspace();
  const [selectedJobId, setSelectedJobId] = useState("");
  const [scoring, setScoring] = useState(false);
  const [scoreData, setScoreData] = useState(null);

  useEffect(() => {
    if (!selectedJobId && activeJobId) {
      setSelectedJobId(String(activeJobId));
    } else if (!selectedJobId && jobs.length > 0) {
      setSelectedJobId(String(jobs[0].id));
    }
  }, [activeJobId, jobs, selectedJobId]);

  const effectiveResumeId = selectedResumeId || (resumes[0]?.resume_id ?? "");
  const effectiveJobId = selectedJobId || (activeJobId ? String(activeJobId) : jobs[0]?.id ? String(jobs[0].id) : "");

  const runScore = async (resumeId, jobId) => {
    if (!resumes.length || !jobId) return;
    setScoring(true);
    try {
      const data = await api.scoreResumes({
        resume_id: resumeId || undefined,
        job_id: Number(jobId),
      });
      setScoreData(data);
    } catch (err) {
      showToast(err.message, true);
    } finally {
      setScoring(false);
    }
  };

  useEffect(() => {
    if (resumes.length > 0 && effectiveJobId && effectiveResumeId) {
      runScore(effectiveResumeId, effectiveJobId);
    } else {
      setScoreData(null);
    }
  }, [effectiveResumeId, effectiveJobId, resumes.length]);

  if (!resumes.length) {
    return (
      <>
        <PageBanner
          title="AI Resume Scoring System"
          subtitle="Compute explainable Job-Match Scores (0-100) using TF-IDF & Cosine Similarity separately from general Resume Quality."
        />
        <div className="card">
          <p className="muted-caption">
            Upload candidate resumes on the <strong>Resume Upload</strong> page to compute job-match and resume-quality scores.
          </p>
        </div>
      </>
    );
  }

  const entry = scoreData?.scores?.[0];
  const match = entry?.job_match_score;
  const quality = entry?.resume_quality;

  return (
    <>
      <PageBanner
        title="AI Resume Scoring System"
        subtitle="Compare Job-Match Score (relevance to selected job requirements) separately from General Resume Quality (completeness & structure)."
      />

      <div className="card">
        <div className="form-grid">
          <div>
            <label className="field-label" htmlFor="score-resume-select">
              Candidate Resume
            </label>
            <select
              id="score-resume-select"
              value={effectiveResumeId}
              onChange={(e) => setSelectedResumeId(e.target.value)}
            >
              {resumes.map((r) => (
                <option key={r.resume_id} value={r.resume_id}>
                  {r.candidate_name} ({r.filename})
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="field-label" htmlFor="score-job-select">
              Target Job Requirement
            </label>
            <select
              id="score-job-select"
              value={effectiveJobId}
              onChange={(e) => setSelectedJobId(e.target.value)}
            >
              {jobs.map((j) => (
                <option key={j.id} value={j.id}>
                  {j.job_title}
                  {j.company_name ? ` — ${j.company_name}` : ""}
                  {j.is_active ? " (Active)" : ""}
                </option>
              ))}
            </select>
          </div>
        </div>
        <div className="btn-row">
          <button
            type="button"
            className="btn btn-primary"
            disabled={scoring || !effectiveJobId}
            onClick={() => runScore(effectiveResumeId, effectiveJobId)}
          >
            {scoring ? "Computing Breakdown..." : "Recompute AI Score Breakdown"}
          </button>
        </div>
      </div>

      {entry ? (
        <>
          <div className="kpi-grid kpi-grid-4">
            <KpiCard
              label="Job-Match Score"
              value={`${match.job_match_score_pct.toFixed(1)} / 100`}
              subtext={`Relevance to ${scoreData.job.job_title}`}
            />
            <KpiCard
              label="TF-IDF Cosine Similarity"
              value={`${match.tfidf_similarity_pct.toFixed(1)}%`}
              subtext="Textual & semantic overlap"
            />
            <KpiCard
              label="Required Skills Match"
              value={`${match.required_skills_pct.toFixed(1)}%`}
              subtext="Mandatory technical skills"
            />
            <KpiCard
              label="General Resume Quality"
              value={`${quality.quality_score_pct.toFixed(1)} / 100`}
              subtext={`Grade: ${quality.quality_grade} (job-independent)`}
            />
          </div>

          <div className="grid-2">
            <div className="card">
              <h3>Job-Match Score Breakdown ({match.job_match_score_pct.toFixed(1)} / 100)</h3>
              <p className="muted-caption">
                Measures how closely this candidate aligns with the selected role's description, required skills, experience, education, and certifications.
              </p>
              {match.components.map((comp) => (
                <div key={comp.factor} style={{ marginTop: "0.85rem" }}>
                  <div className="card-header-row" style={{ marginBottom: "0.2rem" }}>
                    <strong>
                      {comp.factor} ({comp.weight_pct}% weight)
                    </strong>
                    <span>
                      <strong>{comp.score_pct.toFixed(1)}%</strong>
                    </span>
                  </div>
                  <div className="score-bar-track">
                    <div
                      className="score-bar-fill"
                      style={{ width: `${Math.min(100, Math.max(0, comp.score_pct))}%` }}
                    />
                  </div>
                  <p className="muted-caption">{comp.explanation}</p>
                </div>
              ))}
            </div>

            <div className="card">
              <h3>General Resume Quality Breakdown ({quality.quality_score_pct.toFixed(1)} / 100)</h3>
              <p className="muted-caption">
                Evaluates intrinsic resume completeness, structure, measurable impact cues, and documentation — independent of any specific job posting.
              </p>
              {quality.section_scores.map((sec) => {
                const pct = sec.max_score ? (sec.score / sec.max_score) * 100 : 0;
                return (
                  <div key={sec.criterion} style={{ marginTop: "0.85rem" }}>
                    <div className="card-header-row" style={{ marginBottom: "0.2rem" }}>
                      <strong>{sec.criterion}</strong>
                      <span>
                        <strong>
                          {sec.score} / {sec.max_score}
                        </strong>
                      </span>
                    </div>
                    <div className="score-bar-track">
                      <div className="score-bar-fill quality" style={{ width: `${pct}%` }} />
                    </div>
                    <p className="muted-caption">{sec.explanation}</p>
                  </div>
                );
              })}

              {quality.improvement_tips?.length ? (
                <div className="alert alert-info" style={{ marginTop: "1rem", marginBottom: 0 }}>
                  <strong>Resume Quality Suggestions:</strong>
                  <ul className="styled-list" style={{ marginBottom: 0 }}>
                    {quality.improvement_tips.map((tip, idx) => (
                      <li key={idx}>{tip}</li>
                    ))}
                  </ul>
                </div>
              ) : null}
            </div>
          </div>
        </>
      ) : null}
    </>
  );
}
