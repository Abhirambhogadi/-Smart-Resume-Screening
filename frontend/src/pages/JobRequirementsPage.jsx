import React, { useEffect, useState } from "react";
import { api } from "../api/client";
import PageBanner from "../components/PageBanner";
import SkillPills from "../components/SkillPills";
import { useWorkspace } from "../context/WorkspaceContext";

const EMPTY_FORM = {
  id: null,
  job_title: "",
  company_name: "",
  raw_text: "",
  required_skills: "",
  preferred_skills: "",
  min_education: "Bachelor's",
  min_experience_years: 1.0,
  required_certifications: "",
  job_location: "",
  employment_type: "Full-time",
  salary_range: "",
  set_active: true,
};

const EDU_OPTIONS = ["Any", "Diploma", "Bachelor's", "Master's", "PhD"];
const EMP_TYPES = ["Full-time", "Internship", "Contract", "Part-time", "Hybrid / Remote"];

export default function JobRequirementsPage() {
  const {
    jobs,
    activeJobId,
    templates,
    resumes,
    refreshWorkspace,
    runScreening,
    showToast,
  } = useWorkspace();

  const [form, setForm] = useState(EMPTY_FORM);
  const [selectedTpl, setSelectedTpl] = useState("");
  const [saving, setSaving] = useState(false);

  const loadJobIntoForm = (job) => {
    if (!job) {
      setForm(EMPTY_FORM);
      return;
    }
    setForm({
      id: job.id,
      job_title: job.job_title || "",
      company_name: job.company_name || "",
      raw_text: job.raw_text || "",
      required_skills: (job.required_skills || []).join(", "),
      preferred_skills: (job.preferred_skills || []).join(", "),
      min_education: job.min_education || "Any",
      min_experience_years: job.min_experience_years ?? 0.0,
      required_certifications: (job.required_certifications || []).join(", "),
      job_location: job.job_location || "",
      employment_type: job.employment_type || "Full-time",
      salary_range: job.salary_range || "",
      set_active: Boolean(job.is_active),
    });
  };

  useEffect(() => {
    if (!form.id && form.raw_text === "" && jobs.length > 0) {
      const active = jobs.find((j) => j.id === activeJobId) || jobs[0];
      loadJobIntoForm(active);
    }
  }, [jobs, activeJobId]);

  const parseList = (str) =>
    str
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean);

  const handleApplyTemplate = () => {
    const tpl = templates.find((t) => t.id === selectedTpl);
    if (!tpl) return;
    setForm((prev) => ({
      ...prev,
      job_title: tpl.name,
      raw_text: tpl.raw_text,
      required_skills: "",
    }));
    showToast(`Loaded "${tpl.name}" text into the editor.`);
  };

  const handleSave = async (andRun = false) => {
    if (form.raw_text.trim().length < 20) {
      showToast("Job description must contain at least 20 characters.", true);
      return;
    }
    setSaving(true);
    try {
      const payload = {
        job_title: form.job_title.trim(),
        company_name: form.company_name.trim(),
        raw_text: form.raw_text,
        required_skills: parseList(form.required_skills),
        preferred_skills: parseList(form.preferred_skills),
        min_education: form.min_education,
        min_experience_years: Number(form.min_experience_years) || 0,
        required_certifications: parseList(form.required_certifications),
        job_location: form.job_location.trim(),
        employment_type: form.employment_type,
        salary_range: form.salary_range.trim(),
        set_active: Boolean(form.set_active),
      };

      let savedJob;
      if (form.id) {
        const res = await api.updateJob(form.id, payload);
        savedJob = res.job;
        showToast(`Updated "${savedJob.job_title}".`);
      } else {
        const res = await api.createJob(payload);
        savedJob = res.job;
        showToast(`Created new job requirement "${savedJob.job_title}".`);
      }
      await refreshWorkspace();
      if (savedJob) loadJobIntoForm(savedJob);
      if (andRun) {
        await runScreening();
      }
    } catch (err) {
      showToast(err.message, true);
    } finally {
      setSaving(false);
    }
  };

  const handleSelectActive = async (jobId) => {
    try {
      const res = await api.selectJob(jobId);
      await refreshWorkspace();
      if (res.job) loadJobIntoForm(res.job);
      showToast(`Selected "${res.job.job_title}" as active screening role.`);
    } catch (err) {
      showToast(err.message, true);
    }
  };

  const handleDelete = async (jobId, title) => {
    if (jobs.length <= 1) {
      showToast("Keep at least one job requirement or add another before deleting.", true);
      return;
    }
    try {
      await api.deleteJob(jobId);
      await refreshWorkspace();
      setForm(EMPTY_FORM);
      showToast(`Deleted "${title}".`);
    } catch (err) {
      showToast(err.message, true);
    }
  };

  return (
    <>
      <PageBanner
        title="Recruiter Job Requirements Management"
        subtitle="Create, edit, select, and delete multiple structured job descriptions with mandatory skills, preferred skills, education, certifications, and compensation."
      />

      <div className="grid-asymmetric">
        <div className="card">
          <div className="card-header-row">
            <h3>Saved Jobs ({jobs.length})</h3>
            <button
              type="button"
              className="btn btn-sm btn-primary"
              onClick={() => setForm({ ...EMPTY_FORM, set_active: true })}
            >
              + New Job Role
            </button>
          </div>

          {jobs.map((job) => (
            <div
              key={job.id}
              className={`job-card-item ${job.is_active ? "active-job" : ""}`}
            >
              <div className="card-header-row" style={{ marginBottom: "0.35rem" }}>
                <strong>
                  {job.job_title}
                  {job.is_active ? " (Active)" : ""}
                </strong>
                <span className="badge badge-neutral">
                  {job.employment_type || "Full-time"}
                </span>
              </div>
              <p className="muted-caption">
                {job.company_name || "Company not set"} &bull;{" "}
                {job.job_location || "Location flexible"}
                {job.salary_range ? ` • ${job.salary_range}` : ""}
              </p>
              <p className="muted-caption">
                Min Exp: <strong>{Number(job.min_experience_years || 0).toFixed(1)} yrs</strong>{" "}
                &bull; Education: <strong>{job.min_education || "Any"}</strong> &bull; Req Skills:{" "}
                <strong>{(job.required_skills || []).length}</strong>
              </p>
              <SkillPills items={(job.required_skills || []).slice(0, 6)} variant="neutral" />
              <div className="btn-row" style={{ marginTop: "0.4rem" }}>
                {!job.is_active ? (
                  <button
                    type="button"
                    className="btn btn-sm btn-accent"
                    onClick={() => handleSelectActive(job.id)}
                  >
                    Select for Analysis
                  </button>
                ) : null}
                <button
                  type="button"
                  className="btn btn-sm btn-outline"
                  onClick={() => loadJobIntoForm(job)}
                >
                  Edit
                </button>
                <button
                  type="button"
                  className="btn btn-sm btn-danger-outline"
                  onClick={() => handleDelete(job.id, job.job_title)}
                >
                  Delete
                </button>
              </div>
            </div>
          ))}
        </div>

        <div className="card">
          <h3>{form.id ? `Edit Job #${form.id}: ${form.job_title}` : "Add New Job Requirement"}</h3>

          <label className="field-label" htmlFor="tpl-select">
            Optional Template Pre-fill
          </label>
          <div className="inline-row">
            <select
              id="tpl-select"
              value={selectedTpl}
              onChange={(e) => setSelectedTpl(e.target.value)}
            >
              <option value="">-- Choose Sample Template --</option>
              {templates.map((t) => (
                <option key={t.id} value={t.id}>
                  {t.name}
                </option>
              ))}
            </select>
            <button
              type="button"
              className="btn btn-outline"
              disabled={!selectedTpl}
              onClick={handleApplyTemplate}
            >
              Load Template
            </button>
          </div>

          <div className="form-grid">
            <div>
              <label className="field-label" htmlFor="job-title">
                Job Title *
              </label>
              <input
                id="job-title"
                type="text"
                value={form.job_title}
                onChange={(e) => setForm((f) => ({ ...f, job_title: e.target.value }))}
                placeholder="e.g., AI / ML Engineer"
              />
            </div>
            <div>
              <label className="field-label" htmlFor="company-name">
                Company Name
              </label>
              <input
                id="company-name"
                type="text"
                value={form.company_name}
                onChange={(e) => setForm((f) => ({ ...f, company_name: e.target.value }))}
                placeholder="e.g., SmartTech AI Labs"
              />
            </div>
          </div>

          <div className="form-grid">
            <div>
              <label className="field-label" htmlFor="job-location">
                Job Location
              </label>
              <input
                id="job-location"
                type="text"
                value={form.job_location}
                onChange={(e) => setForm((f) => ({ ...f, job_location: e.target.value }))}
                placeholder="e.g., Bengaluru / Remote"
              />
            </div>
            <div>
              <label className="field-label" htmlFor="employment-type">
                Employment Type
              </label>
              <select
                id="employment-type"
                value={form.employment_type}
                onChange={(e) => setForm((f) => ({ ...f, employment_type: e.target.value }))}
              >
                {EMP_TYPES.map((t) => (
                  <option key={t} value={t}>
                    {t}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="form-grid">
            <div>
              <label className="field-label" htmlFor="min-edu">
                Minimum Education Qualification
              </label>
              <select
                id="min-edu"
                value={form.min_education}
                onChange={(e) => setForm((f) => ({ ...f, min_education: e.target.value }))}
              >
                {EDU_OPTIONS.map((edu) => (
                  <option key={edu} value={edu}>
                    {edu}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="field-label" htmlFor="min-exp">
                Minimum Experience (Years)
              </label>
              <input
                id="min-exp"
                type="number"
                min="0"
                max="25"
                step="0.5"
                value={form.min_experience_years}
                onChange={(e) =>
                  setForm((f) => ({ ...f, min_experience_years: e.target.value }))
                }
              />
            </div>
          </div>

          <div className="form-grid">
            <div>
              <label className="field-label" htmlFor="req-skills">
                Required Technical Skills (comma-separated)
              </label>
              <input
                id="req-skills"
                type="text"
                value={form.required_skills}
                onChange={(e) => setForm((f) => ({ ...f, required_skills: e.target.value }))}
                placeholder="python, scikit-learn, nlp, tf-idf, sql"
              />
            </div>
            <div>
              <label className="field-label" htmlFor="pref-skills">
                Preferred Skills (comma-separated)
              </label>
              <input
                id="pref-skills"
                type="text"
                value={form.preferred_skills}
                onChange={(e) => setForm((f) => ({ ...f, preferred_skills: e.target.value }))}
                placeholder="docker, fastapi, aws"
              />
            </div>
          </div>

          <div className="form-grid">
            <div>
              <label className="field-label" htmlFor="req-certs">
                Required Certifications (optional, comma-separated)
              </label>
              <input
                id="req-certs"
                type="text"
                value={form.required_certifications}
                onChange={(e) =>
                  setForm((f) => ({ ...f, required_certifications: e.target.value }))
                }
                placeholder="e.g., AWS Certified, TensorFlow Developer"
              />
            </div>
            <div>
              <label className="field-label" htmlFor="salary-range">
                Salary Range (optional)
              </label>
              <input
                id="salary-range"
                type="text"
                value={form.salary_range}
                onChange={(e) => setForm((f) => ({ ...f, salary_range: e.target.value }))}
                placeholder="e.g., 8 - 14 LPA / $90k - $120k"
              />
            </div>
          </div>

          <label className="field-label" htmlFor="job-desc">
            Job Description *
          </label>
          <textarea
            id="job-desc"
            value={form.raw_text}
            onChange={(e) => setForm((f) => ({ ...f, raw_text: e.target.value }))}
            placeholder="Paste detailed job responsibilities, qualifications, and skill expectations..."
          />

          <label className="toggle-row">
            <input
              type="checkbox"
              checked={form.set_active}
              onChange={(e) => setForm((f) => ({ ...f, set_active: e.target.checked }))}
            />
            <span>Set as Active Job for Candidate Screening</span>
          </label>

          <div className="btn-row">
            <button
              type="button"
              className="btn btn-primary"
              disabled={saving}
              onClick={() => handleSave(false)}
            >
              {saving ? "Saving..." : form.id ? "Update Job Requirement" : "Save New Job"}
            </button>
            <button
              type="button"
              className="btn btn-accent"
              disabled={saving || resumes.length === 0}
              onClick={() => handleSave(true)}
            >
              Save &amp; Run Screening
            </button>
          </div>
        </div>
      </div>
    </>
  );
}
