import React, { useState } from "react";
import KpiCard from "../components/KpiCard";
import PageBanner from "../components/PageBanner";
import SkillPills from "../components/SkillPills";
import { useWorkspace } from "../context/WorkspaceContext";

export default function ResumeAnalysisPage() {
  const { resumes, bundle, selectedResumeId, setSelectedResumeId } = useWorkspace();
  const [showCleaned, setShowCleaned] = useState(false);
  const [showRaw, setShowRaw] = useState(false);

  if (!resumes.length) {
    return (
      <>
        <PageBanner
          title="Resume Analysis & NLP Pipeline"
          subtitle="Inspect structured resume parsing, step-by-step NLP text preprocessing, and TF-IDF weighted keywords."
        />
        <div className="card">
          <p className="muted-caption">
            No resumes loaded yet. Upload or load sample resumes on the{" "}
            <strong>Upload Resumes</strong> page.
          </p>
        </div>
      </>
    );
  }

  const resume =
    resumes.find((r) => r.resume_id === selectedResumeId) || resumes[0];
  const prep = bundle?.resume_preprocessings?.[resume.resume_id];
  const match = bundle?.ranked_matches?.find(
    (m) => m.resume_id === resume.resume_id
  );

  return (
    <>
      <PageBanner
        title="Resume Analysis & NLP Pipeline"
        subtitle="Inspect structured resume parsing, step-by-step NLP text preprocessing, and TF-IDF weighted keywords."
      />

      <div className="card">
        <label className="field-label" htmlFor="analysis-select">
          Select Candidate Resume to Inspect
        </label>
        <select
          id="analysis-select"
          value={resume.resume_id}
          onChange={(e) => setSelectedResumeId(e.target.value)}
        >
          {resumes.map((r) => (
            <option key={r.resume_id} value={r.resume_id}>
              {r.candidate_name} ({r.filename})
            </option>
          ))}
        </select>
      </div>

      <div className="grid-2">
        <div className="card">
          <h3>Structured Extracted Profile</h3>
          <p>
            <strong>Resume ID:</strong> <code>{resume.resume_id}</code> &bull;{" "}
            <strong>Format:</strong> {resume.file_type}
          </p>
          <p>
            <strong>Candidate:</strong> {resume.candidate_name}
          </p>
          <p>
            <strong>Email:</strong> {resume.email} &bull; <strong>Phone:</strong>{" "}
            {resume.phone}
          </p>
          <p>
            <strong>Estimated Experience:</strong>{" "}
            {resume.experience_years.toFixed(1)} years
          </p>
          <p>
            <strong>Extracted Technical Skills:</strong>
          </p>
          <SkillPills items={resume.skills} variant="neutral" />

          <p>
            <strong>Education:</strong>
          </p>
          {(resume.education?.length ? resume.education : ["Not explicitly detected"]).map(
            (e, idx) => (
              <p key={idx} className="bullet-line">
                &bull; {e}
              </p>
            )
          )}

          <p>
            <strong>Projects:</strong>
          </p>
          {(resume.projects?.length
            ? resume.projects
            : ["No separate project section detected"]
          ).map((p, idx) => (
            <p key={idx} className="bullet-line">
              &bull; {p}
            </p>
          ))}

          {resume.parse_warnings?.length ? (
            <div className="alert alert-warning">
              {resume.parse_warnings.map((w, idx) => (
                <div key={idx}>{w}</div>
              ))}
            </div>
          ) : null}
        </div>

        <div className="card">
          <h3>NLP Preprocessing Stages (Module 3)</h3>
          {prep ? (
            <>
              <p className="muted-caption">
                Active NLP Backend: <strong>{prep.backend_used.toUpperCase()}</strong>
              </p>
              <div className="kpi-grid kpi-grid-3">
                <KpiCard label="Raw Tokens" value={String(prep.token_count)} />
                <KpiCard label="After Stopwords" value={String(prep.filtered_count)} />
                <KpiCard label="Lemmatized" value={String(prep.lemmatized_count)} />
              </div>

              <button
                type="button"
                className="btn btn-sm btn-outline"
                onClick={() => setShowCleaned((v) => !v)}
              >
                {showCleaned
                  ? "Hide Lowercased & Noise-Removed Text"
                  : "1. View Lowercased & Noise-Removed Text"}
              </button>
              {showCleaned ? (
                <pre className="code-box">{prep.cleaned_text_preview}</pre>
              ) : null}

              <p className="field-label" style={{ marginTop: "0.75rem" }}>
                2. Filtered &amp; Lemmatized Tokens (Sample)
              </p>
              <div className="token-box">{prep.lemmatized_sample.join(", ")}</div>
            </>
          ) : (
            <p className="muted-caption">
              Run the screening pipeline to view NLP preprocessing and TF-IDF vectors.
            </p>
          )}

          {match?.top_tfidf_terms?.length ? (
            <>
              <h3 style={{ marginTop: "1rem" }}>Top TF-IDF Weighted Terms (Module 4)</h3>
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>Term / N-gram</th>
                      <th>TF-IDF Weight</th>
                    </tr>
                  </thead>
                  <tbody>
                    {match.top_tfidf_terms.map(([term, weight]) => (
                      <tr key={term}>
                        <td>{term}</td>
                        <td>{weight.toFixed(4)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          ) : null}
        </div>
      </div>

      <div className="card">
        <div className="card-header-row">
          <h3>Extracted Raw Document Text</h3>
          <button
            type="button"
            className="btn btn-sm btn-outline"
            onClick={() => setShowRaw((v) => !v)}
          >
            {showRaw ? "Collapse Raw Text" : "Expand Raw Text"}
          </button>
        </div>
        {showRaw ? (
          <textarea readOnly value={resume.raw_text} style={{ minHeight: "220px" }} />
        ) : null}
      </div>
    </>
  );
}
