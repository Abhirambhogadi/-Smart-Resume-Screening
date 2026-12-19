import React, { useMemo, useRef, useState } from "react";
import { api } from "../api/client";
import PageBanner from "../components/PageBanner";
import { useWorkspace } from "../context/WorkspaceContext";

export default function UploadResumesPage() {
  const {
    resumes,
    maskPii,
    toggleMaskPii,
    preferSpacy,
    setPreferSpacy,
    refreshWorkspace,
    runScreening,
    setProgress,
    showToast,
  } = useWorkspace();

  const fileInputRef = useRef(null);
  const [queuedFiles, setQueuedFiles] = useState([]);
  const [dragOver, setDragOver] = useState(false);
  const [searchQuery, setSearchQuery] = useState("");
  const [busy, setBusy] = useState(false);
  const [uploadErrors, setUploadErrors] = useState([]);
  const [duplicateNames, setDuplicateNames] = useState([]);
  const [expandedId, setExpandedId] = useState(null);

  const filteredResumes = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    if (!q) return resumes;
    return resumes.filter(
      (r) =>
        r.candidate_name.toLowerCase().includes(q) ||
        r.filename.toLowerCase().includes(q) ||
        (r.skills || []).some((s) => s.toLowerCase().includes(q))
    );
  }, [resumes, searchQuery]);

  const handleQueue = (fileList) => {
    const files = Array.from(fileList || []);
    setQueuedFiles(files);
    setUploadErrors([]);
  };

  const handleUploadSubmit = async () => {
    if (!queuedFiles.length) {
      showToast("Please choose at least one PDF, DOCX, or TXT file first.", true);
      return;
    }
    setBusy(true);
    setUploadErrors([]);
    setDuplicateNames([]);
    setProgress({
      visible: true,
      pct: 40,
      label: `Uploading and parsing ${queuedFiles.length} resume(s)...`,
    });
    try {
      const res = await api.uploadResumes(queuedFiles);
      await refreshWorkspace();
      setQueuedFiles([]);
      if (fileInputRef.current) fileInputRef.current.value = "";
      if (res.errors?.length) {
        setUploadErrors(res.errors);
      }
      if (res.duplicates?.length) {
        setDuplicateNames(res.duplicates);
      }
      showToast(
        `Successfully parsed ${res.uploaded.length} resume(s).${
          res.errors?.length ? ` (${res.errors.length} skipped)` : ""
        }${res.duplicates?.length ? ` (${res.duplicates.length} duplicate updated)` : ""}`
      );
    } catch (err) {
      showToast(err.message, true);
    } finally {
      setBusy(false);
      setProgress({ visible: false, pct: 0, label: "" });
    }
  };

  const handleLoadSamples = async () => {
    setBusy(true);
    setUploadErrors([]);
    setProgress({
      visible: true,
      pct: 45,
      label: "Loading & parsing 8 sample resumes (PDF, DOCX, TXT)...",
    });
    try {
      const res = await api.loadSampleResumes();
      await refreshWorkspace();
      showToast(`Loaded and parsed ${res.loaded_count} sample resumes.`);
    } catch (err) {
      showToast(err.message, true);
    } finally {
      setBusy(false);
      setProgress({ visible: false, pct: 0, label: "" });
    }
  };

  const handleClearAll = async () => {
    setBusy(true);
    try {
      await api.clearResumes();
      await refreshWorkspace();
      setQueuedFiles([]);
      setUploadErrors([]);
      showToast("Cleared uploaded resumes and previous screening results.");
    } catch (err) {
      showToast(err.message, true);
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      <PageBanner
        title="Upload & Parse Resumes"
        subtitle="Upload multiple candidate resumes (PDF, DOCX, TXT) or load built-in sample resumes for instant testing."
      />

      <div className="grid-2">
        <div className="card">
          <h3>Drag &amp; Drop Candidate Resumes</h3>
          <div
            className={`dropzone ${dragOver ? "dragover" : ""}`}
            role="button"
            tabIndex={0}
            aria-label="Upload resumes"
            onClick={() => fileInputRef.current?.click()}
            onKeyDown={(e) => {
              if (e.key === "Enter" || e.key === " ") fileInputRef.current?.click();
            }}
            onDragOver={(e) => {
              e.preventDefault();
              setDragOver(true);
            }}
            onDragLeave={() => setDragOver(false)}
            onDrop={(e) => {
              e.preventDefault();
              setDragOver(false);
              handleQueue(e.dataTransfer.files);
            }}
          >
            <strong>Tap to browse or drag &amp; drop files here</strong>
            <p>Supports multiple PDF, DOCX, and TXT resumes (max 10 MB per file)</p>
            <input
              ref={fileInputRef}
              type="file"
              multiple
              accept=".pdf,.docx,.txt"
              className="hidden"
              onChange={(e) => handleQueue(e.target.files)}
            />
          </div>

          <p className="muted-caption">
            {queuedFiles.length
              ? `${queuedFiles.length} file(s) ready: ${queuedFiles
                  .map((f) => f.name)
                  .join(", ")}`
              : "No files queued."}
          </p>

          {uploadErrors.length ? (
            <div className="alert alert-error">
              {uploadErrors.map((e, i) => (
                <div key={i}>
                  <strong>{e.filename}:</strong> {e.error}
                </div>
              ))}
            </div>
          ) : null}

          {duplicateNames.length ? (
            <div className="alert alert-warning">
              <strong>Duplicate resume detected:</strong>{" "}
              {duplicateNames.join(", ")} already existed and was safely updated in place without
              creating duplicate entries.
            </div>
          ) : null}

          <div className="btn-row">
            <button
              type="button"
              className="btn btn-primary"
              disabled={busy}
              onClick={handleUploadSubmit}
            >
              Process Uploaded Files
            </button>
            <button
              type="button"
              className="btn btn-outline"
              disabled={busy}
              onClick={handleLoadSamples}
            >
              Load Sample Resumes (8)
            </button>
            <button
              type="button"
              className="btn btn-danger-outline"
              disabled={busy}
              onClick={handleClearAll}
            >
              Clear All Resumes
            </button>
          </div>
        </div>

        <div className="card">
          <h3>Privacy &amp; Pipeline Options</h3>
          <label className="toggle-row">
            <input
              type="checkbox"
              checked={maskPii}
              onChange={(e) => toggleMaskPii(e.target.checked)}
            />
            <span>Mask Candidate PII (Email &amp; Phone)</span>
          </label>
          <label className="toggle-row">
            <input
              type="checkbox"
              checked={preferSpacy}
              onChange={(e) => setPreferSpacy(e.target.checked)}
            />
            <span>Prefer spaCy NLP (falls back to NLTK if model absent)</span>
          </label>
          <div className="btn-row">
            <button
              type="button"
              className="btn btn-accent btn-full"
              disabled={busy || resumes.length === 0}
              onClick={() => runScreening(3)}
            >
              Run Screening Pipeline Now
            </button>
          </div>
        </div>
      </div>

      <div className="card">
        <div className="card-header-row">
          <h3>Parsed Resumes Inventory ({filteredResumes.length})</h3>
          {resumes.length > 0 ? (
            <input
              type="text"
              className="search-input"
              placeholder="Search candidate, file, or skill..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
            />
          ) : null}
        </div>

        {filteredResumes.length ? (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Resume ID</th>
                  <th>Candidate Name</th>
                  <th>File</th>
                  <th>Format</th>
                  <th>Email</th>
                  <th>Phone</th>
                  <th>Exp (Yrs)</th>
                  <th>Certifications</th>
                  <th>Projects</th>
                  <th>Extracted Skills</th>
                  <th>Quality</th>
                  <th>Profile</th>
                </tr>
              </thead>
              <tbody>
                {filteredResumes.map((r) => (
                  <React.Fragment key={r.resume_id}>
                    <tr>
                      <td>
                        <code>{r.resume_id}</code>
                      </td>
                      <td>
                        <strong>{r.candidate_name}</strong>
                      </td>
                      <td>{r.filename}</td>
                      <td>{r.file_type}</td>
                      <td>{r.email}</td>
                      <td>{r.phone}</td>
                      <td>{r.experience_years.toFixed(1)}</td>
                      <td>{r.certifications?.length || 0}</td>
                      <td>{r.projects?.length || 0}</td>
                      <td>
                        {r.skills.slice(0, 5).join(", ")}
                        {r.skills.length > 5 ? ` (+${r.skills.length - 5})` : ""}
                      </td>
                      <td>
                        {r.quality ? `${r.quality.quality_score_pct.toFixed(0)}/100` : "—"}
                      </td>
                      <td>
                        <button
                          type="button"
                          className="btn btn-sm btn-outline"
                          onClick={() =>
                            setExpandedId((prev) => (prev === r.resume_id ? null : r.resume_id))
                          }
                        >
                          {expandedId === r.resume_id ? "Hide" : "Inspect"}
                        </button>
                      </td>
                    </tr>
                    {expandedId === r.resume_id ? (
                      <tr>
                        <td colSpan={12} style={{ background: "#F8FAFC" }}>
                          <div className="grid-2" style={{ marginBottom: 0 }}>
                            <div>
                              <p>
                                <strong>Education:</strong>{" "}
                                {r.education?.length ? r.education.join(" | ") : "Not extracted"}
                              </p>
                              <p>
                                <strong>Certifications:</strong>{" "}
                                {r.certifications?.length
                                  ? r.certifications.join(" | ")
                                  : "None detected"}
                              </p>
                            </div>
                            <div>
                              <p>
                                <strong>Experience Summary:</strong>{" "}
                                {r.experience_summary?.length
                                  ? r.experience_summary.slice(0, 3).join(" | ")
                                  : "Check narrative"}
                              </p>
                              <p>
                                <strong>Projects:</strong>{" "}
                                {r.projects?.length
                                  ? r.projects.slice(0, 3).join(" | ")
                                  : "None detected"}
                              </p>
                            </div>
                          </div>
                        </td>
                      </tr>
                    ) : null}
                  </React.Fragment>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <p className="muted-caption">
            Upload resumes or click <strong>Load Sample Resumes (8)</strong> above to
            populate candidates.
          </p>
        )}
      </div>
    </>
  );
}
