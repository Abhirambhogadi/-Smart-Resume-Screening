/* Cross-Platform Frontend Application (Chrome, Edge, Firefox, Safari, Opera, iOS, Android) */
(function () {
  "use strict";

  const HUMAN_STATUSES = [
    "Pending Review",
    "Shortlisted (Human Verified)",
    "Hold / Further Interview",
    "Not Selected (Human Reviewed)",
  ];

  const state = {
    user: null,
    token: sessionStorage.getItem("srss_token") || null,
    page: "dashboard",
    resumes: [],
    jd: null,
    templates: [],
    bundle: null,
    maskPii: true,
    preferSpacy: false,
    selectedResumeId: null,
    selectedCandidateId: null,
    rankingMinSim: 0,
    chartVersion: Date.now(),
  };

  function setAuthToken(token) {
    state.token = token || null;
    if (token) {
      sessionStorage.setItem("srss_token", token);
    } else {
      sessionStorage.removeItem("srss_token");
    }
  }

  function escapeHtml(value) {
    if (value === null || value === undefined) return "";
    return String(value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function showToast(msg, isError = false) {
    const el = document.getElementById("global-toast");
    el.textContent = msg;
    el.className = "toast" + (isError ? " error" : "");
    clearTimeout(showToast._timer);
    showToast._timer = setTimeout(() => {
      el.classList.add("hidden");
    }, 3600);
  }

  function setProgress(visible, pct = 0, label = "Processing...") {
    const panel = document.getElementById("progress-panel");
    const fill = document.getElementById("progress-fill");
    const txt = document.getElementById("progress-label");
    if (!visible) {
      panel.classList.add("hidden");
      return;
    }
    panel.classList.remove("hidden");
    fill.style.width = `${pct}%`;
    txt.textContent = label;
  }

  async function apiFetch(url, options = {}) {
    const headers = { ...(options.headers || {}) };
    if (state.token && !headers.Authorization) {
      headers.Authorization = `Bearer ${state.token}`;
    }
    const opts = {
      credentials: "include",
      ...options,
      headers,
    };
    if (opts.body && !(opts.body instanceof FormData) && !opts.headers["Content-Type"]) {
      opts.headers["Content-Type"] = "application/json";
    }
    const resp = await fetch(url, opts);
    if (resp.status === 401 && !url.includes("/api/auth/")) {
      setAuthToken(null);
      state.user = null;
      renderShell();
      throw new Error("Session expired. Please sign in again.");
    }
    if (!resp.ok) {
      let detail = `Request failed (${resp.status})`;
      try {
        const errJson = await resp.json();
        detail = errJson.detail || detail;
      } catch (_) {}
      throw new Error(detail);
    }
    const ctype = resp.headers.get("content-type") || "";
    if (ctype.includes("application/json")) {
      return resp.json();
    }
    return resp;
  }

  function toggleMobileMenu(open) {
    const sb = document.getElementById("sidebar");
    const bd = document.getElementById("sidebar-backdrop");
    const btn = document.getElementById("btn-menu-toggle");
    if (open) {
      sb.classList.add("open");
      bd.classList.remove("hidden");
      btn.setAttribute("aria-expanded", "true");
    } else {
      sb.classList.remove("open");
      bd.classList.add("hidden");
      btn.setAttribute("aria-expanded", "false");
    }
  }

  function updateSidebarMeta() {
    document.getElementById("sb-resume-count").textContent = String(state.resumes.length);
    document.getElementById("sb-jd-title").textContent =
      (state.jd && state.jd.job_title) || "Not Set";
    if (state.user) {
      document.getElementById("user-display-name").textContent = state.user.full_name;
      document.getElementById("user-display-email").textContent = state.user.email;
    }
    document.querySelectorAll(".nav-item").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.page === state.page);
    });
  }

  async function syncWorkspaceData() {
    const [resData, jdData, tplData, scrData] = await Promise.all([
      apiFetch(`/api/resumes?reveal_pii=${!state.maskPii}`),
      apiFetch("/api/jd"),
      apiFetch("/api/jd/templates"),
      apiFetch("/api/screening/latest"),
    ]);
    state.resumes = resData.resumes || [];
    state.jd = jdData.jd || null;
    state.templates = tplData.templates || [];
    state.bundle = scrData.bundle || null;
    if (state.resumes.length && !state.selectedResumeId) {
      state.selectedResumeId = state.resumes[0].resume_id;
    }
    if (state.bundle && state.bundle.ranked_matches.length && !state.selectedCandidateId) {
      state.selectedCandidateId = state.bundle.ranked_matches[0].resume_id;
    }
    state.chartVersion = Date.now();
    updateSidebarMeta();
  }

  async function runScreeningPipeline(nClusters = 3) {
    try {
      setProgress(true, 25, "Running NLP preprocessing & TF-IDF extraction...");
      const res = await apiFetch("/api/screening/run", {
        method: "POST",
        body: JSON.stringify({ n_clusters: nClusters, prefer_spacy: state.preferSpacy }),
      });
      setProgress(true, 90, "Updating rankings, classification, and clusters...");
      state.bundle = res.bundle;
      if (state.bundle && state.bundle.ranked_matches.length) {
        state.selectedCandidateId = state.bundle.ranked_matches[0].resume_id;
      }
      state.chartVersion = Date.now();
      setProgress(false);
      showToast(`Screened ${state.bundle.ranked_matches.length} candidate(s) successfully.`);
      renderCurrentPage();
    } catch (err) {
      setProgress(false);
      showToast(err.message, true);
    }
  }

  async function loadSampleResumesAndScreen() {
    try {
      setProgress(true, 35, "Parsing sample PDF, DOCX, and TXT resumes...");
      await apiFetch("/api/resumes/load-samples", { method: "POST" });
      await syncWorkspaceData();
      await runScreeningPipeline(3);
    } catch (err) {
      setProgress(false);
      showToast(err.message, true);
    }
  }

  function pillsHtml(items, variant = "neutral", emptyText = "None") {
    if (!items || !items.length) {
      return `<p style="color:#64748B;font-size:0.85rem;margin:0.25rem 0;">${escapeHtml(emptyText)}</p>`;
    }
    return `<div class="pills-wrap">${items
      .map((s) => `<span class="pill pill-${variant}">${escapeHtml(s)}</span>`)
      .join("")}</div>`;
  }

  function bannerHtml(title, subtitle) {
    return `<div class="page-banner"><h1>${escapeHtml(title)}</h1><p>${escapeHtml(subtitle)}</p></div>`;
  }

  function fairnessHtml() {
    return `<div class="fairness-banner">
      <strong>Human-in-the-Loop &amp; Fairness Guardrail:</strong>
      Similarity scores and ML predictions are decision-support indicators only.
      No candidate is automatically rejected based solely on AI scores; recruiters finalize all decisions on <em>Candidate Profile</em>.
    </div>`;
  }

  // ---- Page Renderers (1..10) ----

  function renderDashboard(root) {
    const b = state.bundle;
    if (!b) {
      root.innerHTML = `
        ${bannerHtml("Recruiter Dashboard", "Smart Resume Screening System Using NLP and Machine Learning — Cross-platform cloud workspace.")}
        <div class="kpi-grid">
          <div class="kpi-card"><div class="kpi-label">Resumes Uploaded</div><div class="kpi-value">${state.resumes.length}</div><div class="kpi-sub">Ready in workspace</div></div>
          <div class="kpi-card"><div class="kpi-label">Candidates Analyzed</div><div class="kpi-value">0</div><div class="kpi-sub">Pending screening</div></div>
          <div class="kpi-card"><div class="kpi-label">Average Match</div><div class="kpi-value">0.0%</div><div class="kpi-sub">Cosine similarity</div></div>
          <div class="kpi-card"><div class="kpi-label">Shortlisted</div><div class="kpi-value">0</div><div class="kpi-sub">Human-verified / Fit</div></div>
          <div class="kpi-card"><div class="kpi-label">Top Candidate</div><div class="kpi-value">&mdash;</div><div class="kpi-sub">Run pipeline</div></div>
        </div>
        <div class="card">
          <h3>Get Started in One Click</h3>
          <p>Upload candidate resumes (PDF, DOCX, TXT) or load the 8 built-in sample resumes to evaluate the complete NLP + ML screening pipeline.</p>
          <div class="btn-row">
            <button id="dash-btn-sample" class="btn btn-primary" type="button">Load Sample Data &amp; Screen Now</button>
            <button id="dash-btn-upload" class="btn btn-outline" type="button">Go to Upload Resumes</button>
            <button id="dash-btn-jd" class="btn btn-outline" type="button">Configure Job Description</button>
          </div>
        </div>`;
      document.getElementById("dash-btn-sample").onclick = loadSampleResumesAndScreen;
      document.getElementById("dash-btn-upload").onclick = () => navigateTo("upload");
      document.getElementById("dash-btn-jd").onclick = () => navigateTo("jd");
      return;
    }

    const ranked = b.ranked_matches || [];
    const avgSim = ranked.length
      ? (ranked.reduce((acc, r) => acc + r.similarity_score_pct, 0) / ranked.length).toFixed(1)
      : "0.0";
    const shortlisted = ranked.filter(
      (r) =>
        r.human_review_status === "Shortlisted (Human Verified)" ||
        (r.human_review_status === "Pending Review" && r.combined_match_pct >= 55)
    ).length;
    const top = ranked[0];

    root.innerHTML = `
      ${bannerHtml("Recruiter Dashboard", "Real-time overview of candidates, skill coverage, and ML insights.")}
      <div class="kpi-grid">
        <div class="kpi-card"><div class="kpi-label">Resumes Uploaded</div><div class="kpi-value">${state.resumes.length}</div><div class="kpi-sub">PDF / DOCX / TXT</div></div>
        <div class="kpi-card"><div class="kpi-label">Candidates Analyzed</div><div class="kpi-value">${ranked.length}</div><div class="kpi-sub">5-layer NLP + ML</div></div>
        <div class="kpi-card"><div class="kpi-label">Average Match %</div><div class="kpi-value">${avgSim}%</div><div class="kpi-sub">Cosine similarity</div></div>
        <div class="kpi-card"><div class="kpi-label">Shortlisted / Priority</div><div class="kpi-value">${shortlisted}</div><div class="kpi-sub">Incl. human-verified</div></div>
        <div class="kpi-card"><div class="kpi-label">Top Candidate</div><div class="kpi-value">${escapeHtml(top ? top.candidate_name : "—")}</div><div class="kpi-sub">${top ? `${top.similarity_score_pct.toFixed(1)}% similarity` : ""}</div></div>
      </div>
      ${fairnessHtml()}
      <div class="grid-asymmetric">
        <div class="card">
          <h3>Active Job Description</h3>
          <p><strong>Role:</strong> ${escapeHtml(b.job_description.job_title)}</p>
          <p><strong>Min Experience:</strong> ${b.job_description.min_experience_years.toFixed(1)} years</p>
          <p><strong>Required Skills (${b.job_description.required_skills.length}):</strong></p>
          ${pillsHtml(b.job_description.required_skills, "neutral")}
        </div>
        <div class="card">
          <h3>Top Candidate Ranking Table</h3>
          <div class="table-wrap">
            <table>
              <thead><tr><th>Rank</th><th>Candidate</th><th>Skills Match</th><th>Similarity Score</th><th>Status</th></tr></thead>
              <tbody>
                ${ranked.map((r) => `
                  <tr>
                    <td><strong>#${r.rank}</strong></td>
                    <td>${escapeHtml(r.candidate_name)}</td>
                    <td>${escapeHtml(r.matched_skills.slice(0, 4).join(", "))}${r.matched_skills.length > 4 ? ` (+${r.matched_skills.length - 4})` : ""}</td>
                    <td><strong>${r.similarity_score_pct.toFixed(2)}%</strong></td>
                    <td>${escapeHtml(r.human_review_status !== "Pending Review" ? r.human_review_status : r.ai_advisory_label)}</td>
                  </tr>
                `).join("")}
              </tbody>
            </table>
          </div>
        </div>
      </div>
      <div class="grid-2">
        <div class="card">
          <h3>Similarity vs Skill Match</h3>
          <img class="chart-img" src="/api/charts/ranking?v=${state.chartVersion}" alt="Candidate ranking comparison chart" loading="lazy" />
        </div>
        <div class="card">
          <h3>Predicted Resume Category Distribution</h3>
          <img class="chart-img" src="/api/charts/categories?v=${state.chartVersion}" alt="Resume category distribution chart" loading="lazy" />
        </div>
      </div>`;
  }

  function renderUpload(root) {
    root.innerHTML = `
      ${bannerHtml("Upload & Parse Resumes", "Drag and drop multiple resumes (PDF, DOCX, TXT) or select files on mobile/desktop.")}
      <div class="grid-2">
        <div class="card">
          <h3>Select Candidate Resumes</h3>
          <div id="dropzone" class="dropzone" tabindex="0" role="button" aria-label="Upload resumes">
            <strong>Tap to browse or drag &amp; drop files here</strong>
            <p>Supports multiple PDF, DOCX, and TXT resumes (max 10 MB each)</p>
            <input id="file-input" type="file" multiple accept=".pdf,.docx,.txt" class="hidden" />
          </div>
          <div id="pending-files" style="font-size:0.85rem;color:#475569;margin-bottom:0.6rem;">No files queued.</div>
          <div class="btn-row">
            <button id="btn-upload-submit" class="btn btn-primary" type="button">Process Uploaded Files</button>
            <button id="btn-load-samples" class="btn btn-outline" type="button">Load Sample Resumes (8)</button>
            <button id="btn-clear-resumes" class="btn btn-danger-outline" type="button">Clear All</button>
          </div>
        </div>
        <div class="card">
          <h3>Privacy &amp; NLP Pipeline Controls</h3>
          <label class="toggle-row">
            <input id="chk-mask-pii" type="checkbox" ${state.maskPii ? "checked" : ""} />
            <span>Mask Candidate PII (Email &amp; Phone)</span>
          </label>
          <label class="toggle-row">
            <input id="chk-spacy" type="checkbox" ${state.preferSpacy ? "checked" : ""} />
            <span>Prefer spaCy NLP (falls back to NLTK if model absent)</span>
          </label>
          <div class="btn-row">
            <button id="btn-upload-run" class="btn btn-accent btn-full" type="button" ${state.resumes.length ? "" : "disabled"}>
              Run Screening Pipeline Now
            </button>
          </div>
        </div>
      </div>
      <div class="card">
        <h3>Parsed Resumes Inventory (${state.resumes.length})</h3>
        ${
          state.resumes.length
            ? `<div class="table-wrap"><table>
                <thead><tr><th>ID</th><th>Candidate</th><th>File</th><th>Format</th><th>Email</th><th>Phone</th><th>Exp</th><th>Skills</th></tr></thead>
                <tbody>
                  ${state.resumes.map((r) => `
                    <tr>
                      <td><code>${escapeHtml(r.resume_id)}</code></td>
                      <td><strong>${escapeHtml(r.candidate_name)}</strong></td>
                      <td>${escapeHtml(r.filename)}</td>
                      <td>${escapeHtml(r.file_type)}</td>
                      <td>${escapeHtml(r.email)}</td>
                      <td>${escapeHtml(r.phone)}</td>
                      <td>${r.experience_years.toFixed(1)}y</td>
                      <td>${escapeHtml(r.skills.slice(0, 5).join(", "))}${r.skills.length > 5 ? ` (+${r.skills.length - 5})` : ""}</td>
                    </tr>
                  `).join("")}
                </tbody>
              </table></div>`
            : `<p style="color:#64748B;">No resumes loaded yet. Upload files or click <strong>Load Sample Resumes (8)</strong>.</p>`
        }
      </div>`;

    let queuedFiles = [];
    const dropzone = document.getElementById("dropzone");
    const fileInput = document.getElementById("file-input");
    const pendingLabel = document.getElementById("pending-files");

    function updateQueued(files) {
      queuedFiles = Array.from(files || []);
      pendingLabel.textContent = queuedFiles.length
        ? `${queuedFiles.length} file(s) ready: ${queuedFiles.map((f) => f.name).join(", ")}`
        : "No files queued.";
    }

    dropzone.onclick = () => fileInput.click();
    dropzone.onkeydown = (e) => { if (e.key === "Enter" || e.key === " ") fileInput.click(); };
    fileInput.onchange = (e) => updateQueued(e.target.files);
    dropzone.ondragover = (e) => { e.preventDefault(); dropzone.classList.add("dragover"); };
    dropzone.ondragleave = () => dropzone.classList.remove("dragover");
    dropzone.ondrop = (e) => {
      e.preventDefault();
      dropzone.classList.remove("dragover");
      updateQueued(e.dataTransfer.files);
    };

    document.getElementById("chk-mask-pii").onchange = async (e) => {
      state.maskPii = e.target.checked;
      await syncWorkspaceData();
      renderCurrentPage();
    };
    document.getElementById("chk-spacy").onchange = (e) => {
      state.preferSpacy = e.target.checked;
    };

    document.getElementById("btn-upload-submit").onclick = async () => {
      if (!queuedFiles.length) {
        showToast("Please select PDF, DOCX, or TXT files first.", true);
        return;
      }
      try {
        setProgress(true, 35, `Uploading and parsing ${queuedFiles.length} file(s)...`);
        const fd = new FormData();
        queuedFiles.forEach((f) => fd.append("files", f));
        const res = await apiFetch("/api/resumes/upload", { method: "POST", body: fd });
        setProgress(false);
        await syncWorkspaceData();
        showToast(`Parsed ${res.uploaded.length} resume(s).${res.errors.length ? ` (${res.errors.length} skipped)` : ""}`);
        renderCurrentPage();
      } catch (err) {
        setProgress(false);
        showToast(err.message, true);
      }
    };

    document.getElementById("btn-load-samples").onclick = async () => {
      try {
        setProgress(true, 45, "Loading sample resumes...");
        const res = await apiFetch("/api/resumes/load-samples", { method: "POST" });
        await syncWorkspaceData();
        setProgress(false);
        showToast(`Loaded ${res.loaded_count} sample resumes.`);
        renderCurrentPage();
      } catch (err) {
        setProgress(false);
        showToast(err.message, true);
      }
    };

    document.getElementById("btn-clear-resumes").onclick = async () => {
      await apiFetch("/api/resumes", { method: "DELETE" });
      await syncWorkspaceData();
      showToast("Cleared uploaded resumes.");
      renderCurrentPage();
    };

    document.getElementById("btn-upload-run").onclick = () => runScreeningPipeline(3);
  }

  function renderJobDescription(root) {
    const jd = state.jd || { job_title: "", raw_text: "", custom_skills: [], min_experience_years: 1, parsed_jd: null };
    const parsed = jd.parsed_jd;
    root.innerHTML = `
      ${bannerHtml("Job Description Management", "Load templates or customize role requirements, skills, and experience thresholds.")}
      <div class="grid-2">
        <div class="card">
          <h3>Job Description Editor</h3>
          <label class="field-label" for="jd-tpl">Load Sample Template</label>
          <div class="btn-row" style="margin-top:0.25rem;margin-bottom:0.75rem;">
            <select id="jd-tpl" style="flex:1;">
              <option value="">-- Select Template --</option>
              ${state.templates.map((t) => `<option value="${escapeHtml(t.id)}">${escapeHtml(t.name)}</option>`).join("")}
            </select>
            <button id="btn-apply-tpl" class="btn btn-outline" type="button">Apply</button>
          </div>
          <label class="field-label" for="jd-title-in">Job Title</label>
          <input id="jd-title-in" type="text" value="${escapeHtml(jd.job_title)}" />
          <label class="field-label" for="jd-text-in" style="margin-top:0.65rem;display:block;">Job Description Text</label>
          <textarea id="jd-text-in">${escapeHtml(jd.raw_text)}</textarea>
          <label class="field-label" for="jd-skills-in" style="margin-top:0.65rem;display:block;">Required Skills (comma-separated)</label>
          <input id="jd-skills-in" type="text" value="${escapeHtml((jd.custom_skills || []).join(", "))}" />
          <label class="field-label" for="jd-exp-in" style="margin-top:0.65rem;display:block;">Minimum Experience (Years)</label>
          <input id="jd-exp-in" type="number" min="0" max="25" step="0.5" value="${jd.min_experience_years || 0}" />
          <div class="btn-row">
            <button id="btn-save-jd" class="btn btn-primary" type="button">Save &amp; Analyze JD</button>
            <button id="btn-save-run-jd" class="btn btn-accent" type="button" ${state.resumes.length ? "" : "disabled"}>Save JD &amp; Run Screening</button>
          </div>
        </div>
        <div class="card">
          <h3>Extracted Job Requirements</h3>
          ${
            parsed
              ? `<p><strong>Role:</strong> ${escapeHtml(parsed.job_title)}</p>
                 <p><strong>Experience Requirement:</strong> ${parsed.min_experience_years.toFixed(1)} years</p>
                 <p><strong>Required Skills (${parsed.required_skills.length}):</strong></p>
                 ${pillsHtml(parsed.required_skills, "neutral")}
                 <p><strong>Qualifications:</strong></p>
                 ${(parsed.qualifications || []).length ? parsed.qualifications.map((q) => `<p style="margin:0.2rem 0;font-size:0.86rem;">&bull; ${escapeHtml(q)}</p>`).join("") : `<p style="color:#64748B;font-size:0.85rem;">No explicit degree line parsed.</p>`}
                 <p style="margin-top:0.6rem;"><strong>Important Keywords:</strong></p>
                 ${pillsHtml(parsed.important_keywords, "neutral")}`
              : `<p style="color:#64748B;">Save a job description to inspect extracted requirements.</p>`
          }
        </div>
      </div>`;

    document.getElementById("btn-apply-tpl").onclick = () => {
      const id = document.getElementById("jd-tpl").value;
      const tpl = state.templates.find((t) => t.id === id);
      if (tpl) {
        document.getElementById("jd-text-in").value = tpl.raw_text;
        document.getElementById("jd-title-in").value = tpl.name;
        document.getElementById("jd-skills-in").value = "";
        showToast(`Loaded template "${tpl.name}". Click Save & Analyze JD.`);
      }
    };

    async function saveJd(andRun) {
      try {
        const skills = document.getElementById("jd-skills-in").value
          .split(",").map((s) => s.trim()).filter(Boolean);
        const res = await apiFetch("/api/jd", {
          method: "PUT",
          body: JSON.stringify({
            job_title: document.getElementById("jd-title-in").value,
            raw_text: document.getElementById("jd-text-in").value,
            custom_required_skills: skills,
            min_experience_years: parseFloat(document.getElementById("jd-exp-in").value || "0"),
          }),
        });
        state.jd = res.jd;
        updateSidebarMeta();
        showToast("Job description saved and analyzed.");
        if (andRun) {
          await runScreeningPipeline(3);
        } else {
          renderCurrentPage();
        }
      } catch (err) {
        showToast(err.message, true);
      }
    }

    document.getElementById("btn-save-jd").onclick = () => saveJd(false);
    document.getElementById("btn-save-run-jd").onclick = () => saveJd(true);
  }

  function renderAnalysis(root) {
    if (!state.resumes.length) {
      root.innerHTML = `${bannerHtml("Resume Analysis & NLP Pipeline", "Inspect parsed resume entities, NLP preprocessing, and TF-IDF terms.")}<div class="card"><p>Upload or load sample resumes first.</p></div>`;
      return;
    }
    const sel = state.resumes.find((r) => r.resume_id === state.selectedResumeId) || state.resumes[0];
    state.selectedResumeId = sel.resume_id;
    const prep = state.bundle && state.bundle.resume_preprocessings[sel.resume_id];
    const match = state.bundle && state.bundle.ranked_matches.find((m) => m.resume_id === sel.resume_id);

    root.innerHTML = `
      ${bannerHtml("Resume Analysis & NLP Pipeline", "Structured entity extraction, NLTK/spaCy text cleaning, and TF-IDF feature weights.")}
      <div class="card">
        <label class="field-label" for="ana-select">Select Candidate Resume</label>
        <select id="ana-select">
          ${state.resumes.map((r) => `<option value="${escapeHtml(r.resume_id)}" ${r.resume_id === sel.resume_id ? "selected" : ""}>${escapeHtml(r.candidate_name)} (${escapeHtml(r.filename)})</option>`).join("")}
        </select>
      </div>
      <div class="grid-2">
        <div class="card">
          <h3>Structured Extracted Profile</h3>
          <p><strong>ID:</strong> <code>${escapeHtml(sel.resume_id)}</code> &bull; <strong>Format:</strong> ${escapeHtml(sel.file_type)}</p>
          <p><strong>Candidate:</strong> ${escapeHtml(sel.candidate_name)}</p>
          <p><strong>Email:</strong> ${escapeHtml(sel.email)} &bull; <strong>Phone:</strong> ${escapeHtml(sel.phone)}</p>
          <p><strong>Experience:</strong> ${sel.experience_years.toFixed(1)} years</p>
          <p><strong>Extracted Skills:</strong></p>
          ${pillsHtml(sel.skills, "neutral")}
          <p><strong>Education:</strong></p>
          ${(sel.education || []).map((e) => `<p style="margin:0.15rem 0;font-size:0.86rem;">&bull; ${escapeHtml(e)}</p>`).join("") || `<p style="color:#64748B;">Not detected</p>`}
          <p style="margin-top:0.6rem;"><strong>Projects:</strong></p>
          ${(sel.projects || []).map((p) => `<p style="margin:0.15rem 0;font-size:0.86rem;">&bull; ${escapeHtml(p)}</p>`).join("") || `<p style="color:#64748B;">Not detected</p>`}
        </div>
        <div class="card">
          <h3>NLP Preprocessing &amp; TF-IDF</h3>
          ${
            prep
              ? `<p><strong>Backend:</strong> ${escapeHtml(prep.backend_used.toUpperCase())}</p>
                 <div class="kpi-grid" style="grid-template-columns:repeat(3,minmax(0,1fr));">
                   <div class="kpi-card"><div class="kpi-label">Raw Tokens</div><div class="kpi-value">${prep.token_count}</div></div>
                   <div class="kpi-card"><div class="kpi-label">No Stopwords</div><div class="kpi-value">${prep.filtered_count}</div></div>
                   <div class="kpi-card"><div class="kpi-label">Lemmatized</div><div class="kpi-value">${prep.lemmatized_count}</div></div>
                 </div>
                 <p><strong>Lemmatized Tokens Sample:</strong></p>
                 <p style="font-size:0.84rem;color:#334155;background:#F8FAFC;padding:0.65rem;border-radius:8px;">${escapeHtml(prep.lemmatized_sample.join(", "))}</p>`
              : `<p style="color:#64748B;">Run the screening pipeline to inspect NLP preprocessing and TF-IDF terms.</p>`
          }
          ${
            match && match.top_tfidf_terms && match.top_tfidf_terms.length
              ? `<h3>Top TF-IDF Terms</h3><div class="table-wrap"><table>
                   <thead><tr><th>Term / N-gram</th><th>TF-IDF Weight</th></tr></thead>
                   <tbody>${match.top_tfidf_terms.map(([t, w]) => `<tr><td>${escapeHtml(t)}</td><td>${w.toFixed(4)}</td></tr>`).join("")}</tbody>
                 </table></div>`
              : ""
          }
        </div>
      </div>
      <div class="card">
        <h3>Extracted Raw Text</h3>
        <textarea readonly style="min-height:160px;">${escapeHtml(sel.raw_text)}</textarea>
      </div>`;

    document.getElementById("ana-select").onchange = (e) => {
      state.selectedResumeId = e.target.value;
      renderCurrentPage();
    };
  }

  function renderRanking(root) {
    if (!state.bundle) {
      root.innerHTML = `${bannerHtml("Candidate Ranking", "TF-IDF Cosine Similarity ranking.")}<div class="card"><p>Run the screening pipeline first.</p></div>`;
      return;
    }
    const filtered = state.bundle.ranked_matches.filter((r) => r.similarity_score_pct >= state.rankingMinSim);
    root.innerHTML = `
      ${bannerHtml("Candidate Ranking & Cosine Similarity", "Candidates ranked descending by TF-IDF cosine similarity against the job description.")}
      ${fairnessHtml()}
      <div class="card">
        <div class="form-grid" style="align-items:end;">
          <div>
            <label class="field-label" for="min-sim-range">Minimum Similarity Filter: <strong id="min-sim-val">${state.rankingMinSim}%</strong></label>
            <input id="min-sim-range" type="range" min="0" max="80" step="1" value="${state.rankingMinSim}" style="width:100%;" />
          </div>
          <div class="btn-row" style="justify-content:flex-end;margin-top:0;">
            <a class="btn btn-outline" href="/api/export/csv?reveal_pii=${!state.maskPii}">Download Ranking CSV</a>
          </div>
        </div>
      </div>
      <div class="card">
        <h3>Resume Matching Results</h3>
        <div class="table-wrap">
          <table>
            <thead><tr><th>Rank</th><th>Candidate</th><th>Skills Match</th><th>Similarity Score</th><th>Status</th><th>Action</th></tr></thead>
            <tbody>
              ${filtered.map((r) => `
                <tr>
                  <td><strong>#${r.rank}</strong></td>
                  <td><strong>${escapeHtml(r.candidate_name)}</strong></td>
                  <td>${escapeHtml(r.matched_skills.slice(0, 5).join(", ") || "None")}${r.matched_skills.length > 5 ? ` (+${r.matched_skills.length - 5})` : ""}</td>
                  <td><strong>${r.similarity_score_pct.toFixed(2)}%</strong></td>
                  <td>${escapeHtml(r.human_review_status !== "Pending Review" ? r.human_review_status : `Review (${r.ai_advisory_label})`)}</td>
                  <td><button class="btn btn-sm btn-outline jump-profile" data-id="${escapeHtml(r.resume_id)}" type="button">Profile</button></td>
                </tr>
              `).join("")}
            </tbody>
          </table>
        </div>
      </div>
      <div class="card">
        <h3>Similarity Comparison Chart</h3>
        <img class="chart-img" src="/api/charts/ranking?v=${state.chartVersion}" alt="Ranking chart" />
      </div>`;

    document.getElementById("min-sim-range").oninput = (e) => {
      state.rankingMinSim = Number(e.target.value);
      renderCurrentPage();
    };
    document.querySelectorAll(".jump-profile").forEach((btn) => {
      btn.onclick = () => {
        state.selectedCandidateId = btn.dataset.id;
        navigateTo("profile");
      };
    });
  }

  function renderSkillGap(root) {
    if (!state.bundle) {
      root.innerHTML = `${bannerHtml("Skill Gap Analysis", "Required vs matched vs missing skills.")}<div class="card"><p>Run the screening pipeline first.</p></div>`;
      return;
    }
    const ranked = state.bundle.ranked_matches;
    const sel = ranked.find((r) => r.resume_id === state.selectedCandidateId) || ranked[0];
    state.selectedCandidateId = sel.resume_id;
    const reqCount = (state.bundle.job_description.required_skills || []).length;

    root.innerHTML = `
      ${bannerHtml("Skill Gap Analysis", "Compare required, matched, and missing skills, qualifications, and experience.")}
      <div class="card">
        <label class="field-label" for="gap-select">Select Candidate</label>
        <select id="gap-select">
          ${ranked.map((r) => `<option value="${escapeHtml(r.resume_id)}" ${r.resume_id === sel.resume_id ? "selected" : ""}>#${r.rank} ${escapeHtml(r.candidate_name)} (${r.skill_match_pct.toFixed(1)}% skills)</option>`).join("")}
        </select>
      </div>
      <div class="kpi-grid" style="grid-template-columns:repeat(4,minmax(0,1fr));">
        <div class="kpi-card"><div class="kpi-label">Required Skills</div><div class="kpi-value">${reqCount}</div></div>
        <div class="kpi-card"><div class="kpi-label">Matched Skills</div><div class="kpi-value">${sel.matched_skills.length}</div></div>
        <div class="kpi-card"><div class="kpi-label">Missing Skills</div><div class="kpi-value">${sel.missing_skills.length}</div></div>
        <div class="kpi-card"><div class="kpi-label">Skill Match %</div><div class="kpi-value">${sel.skill_match_pct.toFixed(1)}%</div></div>
      </div>
      <div class="grid-2">
        <div class="card">
          <h3>Matched &amp; Additional Skills</h3>
          <p><strong>Matched Required Skills:</strong></p>
          ${pillsHtml(sel.matched_skills, "matched", "No required skills matched")}
          <p><strong>Additional Candidate Skills:</strong></p>
          ${pillsHtml(sel.extra_skills, "neutral", "None")}
        </div>
        <div class="card">
          <h3>Missing Skills &amp; Experience Fit</h3>
          <p><strong>Missing Skills (Gap):</strong></p>
          ${pillsHtml(sel.missing_skills, "missing", "Zero missing skills!")}
          <p><strong>Experience:</strong> ${escapeHtml(sel.experience_gap_note)}</p>
          <p><strong>Qualification:</strong> ${escapeHtml(sel.qualification_match_note)}</p>
        </div>
      </div>
      <div class="card">
        <h3>Skill Coverage Matrix</h3>
        <img class="chart-img" src="/api/charts/skill_gap?v=${state.chartVersion}" alt="Skill coverage matrix" />
      </div>`;

    document.getElementById("gap-select").onchange = (e) => {
      state.selectedCandidateId = e.target.value;
      renderCurrentPage();
    };
  }

  function renderClassification(root) {
    if (!state.bundle) {
      root.innerHTML = `${bannerHtml("Resume Classification (Logistic Regression)", "Predicted job categories and Stratified K-Fold cross-validation evaluation.")}<div class="card"><p>Run the screening pipeline first.</p></div>`;
      return;
    }
    const ev = state.bundle.classification_evaluation;
    const preds = state.bundle.ranked_matches.map((m) => ({
      rank: m.rank,
      pred: state.bundle.classifications[m.resume_id],
    })).filter((x) => x.pred);

    root.innerHTML = `
      ${bannerHtml("Resume Classification (Logistic Regression)", "Job domain classification evaluated using Stratified K-Fold Cross-Validation.")}
      <div class="card">
        <div class="form-grid" style="align-items:end;">
          <div>
            <label class="field-label" for="cv-folds-in">Stratified K-Fold Splits (2 - 6)</label>
            <input id="cv-folds-in" type="number" min="2" max="6" value="${ev.cv_folds}" />
          </div>
          <div>
            <button id="btn-retrain-clf" class="btn btn-primary btn-full" type="button">Train &amp; Re-Evaluate Classifier</button>
          </div>
        </div>
      </div>
      <div class="kpi-grid" style="grid-template-columns:repeat(4,minmax(0,1fr));">
        <div class="kpi-card"><div class="kpi-label">CV Accuracy</div><div class="kpi-value">${ev.cv_accuracy_mean.toFixed(2)}%</div><div class="kpi-sub">&plusmn;${ev.cv_accuracy_std.toFixed(2)}% (${ev.cv_folds}-fold)</div></div>
        <div class="kpi-card"><div class="kpi-label">CV Precision</div><div class="kpi-value">${ev.cv_precision_weighted.toFixed(2)}%</div><div class="kpi-sub">Weighted</div></div>
        <div class="kpi-card"><div class="kpi-label">CV Recall</div><div class="kpi-value">${ev.cv_recall_weighted.toFixed(2)}%</div><div class="kpi-sub">Weighted</div></div>
        <div class="kpi-card"><div class="kpi-label">CV F1-Score</div><div class="kpi-value">${ev.cv_f1_weighted.toFixed(2)}%</div><div class="kpi-sub">n=${ev.dataset_size} samples</div></div>
      </div>
      <div class="card">
        <h3>Predicted Job Categories for Uploaded Resumes</h3>
        <div class="table-wrap">
          <table>
            <thead><tr><th>Rank</th><th>Candidate</th><th>Predicted Category</th><th>Confidence</th><th>Top Probabilities</th></tr></thead>
            <tbody>
              ${preds.map(({ rank, pred }) => {
                const top3 = Object.entries(pred.class_probabilities || {}).slice(0, 3)
                  .map(([k, v]) => `${k}: ${v.toFixed(1)}%`).join(" | ");
                return `<tr><td>#${rank}</td><td><strong>${escapeHtml(pred.candidate_name)}</strong></td><td>${escapeHtml(pred.predicted_category)}</td><td>${pred.confidence_pct.toFixed(2)}%</td><td>${escapeHtml(top3)}</td></tr>`;
              }).join("")}
            </tbody>
          </table>
        </div>
      </div>
      <div class="grid-2">
        <div class="card">
          <h3>Holdout Confusion Matrix</h3>
          <img class="chart-img" src="/api/charts/confusion_matrix?v=${state.chartVersion}" alt="Confusion matrix" />
        </div>
        <div class="card">
          <h3>Per-Class Evaluation Report</h3>
          <div class="table-wrap">
            <table>
              <thead><tr><th>Category</th><th>Precision</th><th>Recall</th><th>F1-Score</th><th>Support</th></tr></thead>
              <tbody>
                ${ev.classes.map((cls) => {
                  const st = ev.per_class_report[cls] || {};
                  return `<tr><td>${escapeHtml(cls)}</td><td>${((st.precision || 0) * 100).toFixed(1)}%</td><td>${((st.recall || 0) * 100).toFixed(1)}%</td><td>${((st["f1-score"] || 0) * 100).toFixed(1)}%</td><td>${Math.round(st.support || 0)}</td></tr>`;
                }).join("")}
              </tbody>
            </table>
          </div>
        </div>
      </div>`;

    document.getElementById("btn-retrain-clf").onclick = async () => {
      try {
        const folds = Math.max(2, Math.min(6, Number(document.getElementById("cv-folds-in").value || 5)));
        const res = await apiFetch("/api/classification/evaluate", {
          method: "POST",
          body: JSON.stringify({ cv_folds: folds }),
        });
        state.bundle.classification_evaluation = res.classification_evaluation;
        state.chartVersion = Date.now();
        showToast(`Re-evaluated Logistic Regression (${folds}-fold CV).`);
        renderCurrentPage();
      } catch (err) {
        showToast(err.message, true);
      }
    };
  }

  function renderClustering(root) {
    if (!state.bundle) {
      root.innerHTML = `${bannerHtml("Resume Clustering (K-Means)", "Group similar resumes based on TF-IDF features.")}<div class="card"><p>Run the screening pipeline first.</p></div>`;
      return;
    }
    const cl = state.bundle.clustering;
    const maxK = Math.max(2, Math.min(6, state.resumes.length));

    root.innerHTML = `
      ${bannerHtml("Resume Clustering (K-Means)", "Unsupervised grouping of candidate profiles with PCA 2D visualization.")}
      <div class="grid-2">
        <div class="card">
          <h3>Clustering Controls</h3>
          <label class="field-label" for="k-clusters-in">Number of Clusters (K = 2..${maxK})</label>
          <input id="k-clusters-in" type="number" min="2" max="${maxK}" value="${cl.effective_k}" />
          <div class="btn-row">
            <button id="btn-recluster" class="btn btn-primary btn-full" type="button" ${state.resumes.length < 2 ? "disabled" : ""}>Re-Run K-Means Clustering</button>
          </div>
        </div>
        <div class="card">
          <h3>Cluster Metrics</h3>
          <div class="kpi-grid" style="grid-template-columns:repeat(3,minmax(0,1fr));margin-bottom:0;">
            <div class="kpi-card"><div class="kpi-label">Effective K</div><div class="kpi-value">${cl.effective_k}</div></div>
            <div class="kpi-card"><div class="kpi-label">Silhouette</div><div class="kpi-value">${cl.silhouette_score !== null ? cl.silhouette_score.toFixed(4) : "N/A"}</div></div>
            <div class="kpi-card"><div class="kpi-label">Inertia</div><div class="kpi-value">${cl.inertia.toFixed(3)}</div></div>
          </div>
        </div>
      </div>
      <div class="grid-2">
        <div class="card">
          <h3>Cluster Visualization (Matplotlib PCA)</h3>
          <img class="chart-img" src="/api/charts/clusters?v=${state.chartVersion}" alt="K-Means cluster scatter plot" />
        </div>
        <div class="card">
          <h3>Cluster Summaries &amp; Top Keywords</h3>
          <div class="table-wrap">
            <table>
              <thead><tr><th>Cluster</th><th>Size</th><th>Members</th><th>Top Keywords</th></tr></thead>
              <tbody>
                ${cl.summaries.map((s) => `
                  <tr>
                    <td><strong>${escapeHtml(s.cluster_label)}</strong></td>
                    <td>${s.size}</td>
                    <td>${escapeHtml(s.members.join(", "))}</td>
                    <td>${escapeHtml(s.top_keywords.join(", "))}</td>
                  </tr>
                `).join("")}
              </tbody>
            </table>
          </div>
        </div>
      </div>`;

    document.getElementById("btn-recluster").onclick = async () => {
      try {
        const k = Math.max(2, Math.min(maxK, Number(document.getElementById("k-clusters-in").value || 3)));
        const res = await apiFetch("/api/screening/recluster", {
          method: "POST",
          body: JSON.stringify({ n_clusters: k }),
        });
        state.bundle.clustering = res.clustering;
        state.chartVersion = Date.now();
        showToast(`Updated K-Means clustering (K=${res.clustering.effective_k}).`);
        renderCurrentPage();
      } catch (err) {
        showToast(err.message, true);
      }
    };
  }

  function renderProfile(root) {
    if (!state.bundle || !state.bundle.ranked_matches.length) {
      root.innerHTML = `${bannerHtml("Candidate Profile & Recruiter Review", "Detailed candidate evaluation and manual shortlist override.")}<div class="card"><p>Run the screening pipeline first.</p></div>`;
      return;
    }
    const ranked = state.bundle.ranked_matches;
    const match = ranked.find((r) => r.resume_id === state.selectedCandidateId) || ranked[0];
    state.selectedCandidateId = match.resume_id;
    const resume = state.resumes.find((r) => r.resume_id === match.resume_id) || {};
    const pred = state.bundle.classifications[match.resume_id];
    const cl = (state.bundle.clustering.assignments || []).find((a) => a.resume_id === match.resume_id);

    root.innerHTML = `
      ${bannerHtml("Candidate Profile & Recruiter Review", "Inspect full candidate background and finalize human-in-the-loop shortlist decisions.")}
      ${fairnessHtml()}
      <div class="card">
        <div class="form-grid" style="align-items:center;">
          <div>
            <label class="field-label" for="prof-select">Select Candidate</label>
            <select id="prof-select">
              ${ranked.map((r) => `<option value="${escapeHtml(r.resume_id)}" ${r.resume_id === match.resume_id ? "selected" : ""}>Rank #${r.rank} — ${escapeHtml(r.candidate_name)} (${r.similarity_score_pct.toFixed(1)}%)</option>`).join("")}
            </select>
          </div>
          <label class="toggle-row">
            <input id="prof-reveal-pii" type="checkbox" ${!state.maskPii ? "checked" : ""} />
            <span>Reveal Full Email &amp; Phone for Outreach</span>
          </label>
        </div>
      </div>
      <div class="kpi-grid" style="grid-template-columns:repeat(4,minmax(0,1fr));">
        <div class="kpi-card"><div class="kpi-label">Rank</div><div class="kpi-value">#${match.rank} / ${ranked.length}</div></div>
        <div class="kpi-card"><div class="kpi-label">Cosine Similarity</div><div class="kpi-value">${match.similarity_score_pct.toFixed(2)}%</div></div>
        <div class="kpi-card"><div class="kpi-label">Skill Match</div><div class="kpi-value">${match.skill_match_pct.toFixed(1)}%</div></div>
        <div class="kpi-card"><div class="kpi-label">Category</div><div class="kpi-value" style="font-size:1rem;">${escapeHtml(pred ? pred.predicted_category : "N/A")}</div></div>
      </div>
      <div class="grid-2">
        <div class="card">
          <h3>${escapeHtml(resume.candidate_name || match.candidate_name)}</h3>
          <p><strong>Email:</strong> ${escapeHtml(resume.email || "Not Provided")} &bull; <strong>Phone:</strong> ${escapeHtml(resume.phone || "Not Provided")}</p>
          <p><strong>Experience:</strong> ${(resume.experience_years || 0).toFixed(1)} years &bull; <strong>Cluster:</strong> ${escapeHtml(cl ? cl.cluster_label : "N/A")}</p>
          <p><strong>Education:</strong></p>
          ${(resume.education || []).map((e) => `<p style="margin:0.15rem 0;font-size:0.86rem;">&bull; ${escapeHtml(e)}</p>`).join("") || `<p style="color:#64748B;">Not detected</p>`}
          <p style="margin-top:0.6rem;"><strong>Work Experience:</strong></p>
          ${(resume.experience_summary || []).map((e) => `<p style="margin:0.15rem 0;font-size:0.86rem;">&bull; ${escapeHtml(e)}</p>`).join("") || `<p style="color:#64748B;">Check raw resume text</p>`}
          <p style="margin-top:0.6rem;"><strong>Projects:</strong></p>
          ${(resume.projects || []).map((p) => `<p style="margin:0.15rem 0;font-size:0.86rem;">&bull; ${escapeHtml(p)}</p>`).join("") || `<p style="color:#64748B;">Not detected</p>`}
        </div>
        <div>
          <div class="card">
            <h3>Skills &amp; Advisory Summary</h3>
            <p><strong>Matched Required Skills:</strong></p>
            ${pillsHtml(match.matched_skills, "matched", "None")}
            <p><strong>Missing Required Skills:</strong></p>
            ${pillsHtml(match.missing_skills, "missing", "None")}
            <p><strong>AI Advisory:</strong> ${escapeHtml(match.ai_advisory_label)}</p>
            <p><strong>Experience Note:</strong> ${escapeHtml(match.experience_gap_note)}</p>
          </div>
          <div class="card">
            <h3>Recruiter Manual Review &amp; Override</h3>
            <label class="field-label" for="rev-status">Shortlist Decision</label>
            <select id="rev-status">
              ${HUMAN_STATUSES.map((st) => `<option value="${escapeHtml(st)}" ${st === match.human_review_status ? "selected" : ""}>${escapeHtml(st)}</option>`).join("")}
            </select>
            <label class="field-label" for="rev-notes" style="margin-top:0.6rem;display:block;">Reviewer Notes</label>
            <textarea id="rev-notes" style="min-height:90px;" placeholder="Interview feedback or override rationale...">${escapeHtml(match.reviewer_notes || "")}</textarea>
            <div class="btn-row">
              <button id="btn-save-review" class="btn btn-primary btn-full" type="button">Save Recruiter Decision</button>
            </div>
          </div>
        </div>
      </div>`;

    document.getElementById("prof-select").onchange = (e) => {
      state.selectedCandidateId = e.target.value;
      renderCurrentPage();
    };
    document.getElementById("prof-reveal-pii").onchange = async (e) => {
      state.maskPii = !e.target.checked;
      await syncWorkspaceData();
      renderCurrentPage();
    };
    document.getElementById("btn-save-review").onclick = async () => {
      try {
        const status = document.getElementById("rev-status").value;
        const notes = document.getElementById("rev-notes").value;
        await apiFetch(`/api/candidates/${encodeURIComponent(match.resume_id)}/review`, {
          method: "PUT",
          body: JSON.stringify({ status, notes }),
        });
        match.human_review_status = status;
        match.reviewer_notes = notes;
        showToast(`Saved decision "${status}" for ${match.candidate_name}.`);
      } catch (err) {
        showToast(err.message, true);
      }
    };
  }

  function renderAbout(root) {
    root.innerHTML = `
      ${bannerHtml("About the Project", "Smart Resume Screening System Using NLP and Machine Learning — Cloud-Ready Cross-Platform Architecture.")}
      <div class="grid-2">
        <div class="card">
          <h3>5-Layer System Architecture</h3>
          <ol style="padding-left:1.2rem;line-height:1.7;">
            <li><strong>Input Layer:</strong> Cross-device PDF, DOCX, and TXT resume ingestion + Job Description management.</li>
            <li><strong>Preprocessing Layer:</strong> Text extraction, lowercasing, noise removal, tokenization, stop-word filtering, and lemmatization.</li>
            <li><strong>Feature Layer:</strong> Scikit-learn TF-IDF vectorization and normalized skill taxonomy extraction.</li>
            <li><strong>Model Layer:</strong> Cosine Similarity ranking, Logistic Regression classification (Stratified K-Fold CV), and K-Means clustering.</li>
            <li><strong>Output Layer:</strong> Responsive cross-platform dashboard, skill-gap matrix, and human-in-the-loop shortlist persistence.</li>
          </ol>
        </div>
        <div class="card">
          <h3>Cross-Platform &amp; Security Engineering</h3>
          <ul style="padding-left:1.2rem;line-height:1.7;">
            <li><strong>OS &amp; Devices:</strong> Windows 10/11, macOS, Linux/Ubuntu, Android, iOS/iPadOS.</li>
            <li><strong>Browsers:</strong> Google Chrome, Microsoft Edge, Mozilla Firefox, Safari, Opera.</li>
            <li><strong>Concurrency &amp; Auth:</strong> FastAPI backend with PBKDF2-HMAC-SHA256 authentication, HTTP-only session cookies, and SQLite WAL per-user workspace isolation.</li>
            <li><strong>Fairness &amp; Privacy:</strong> Zero automated rejections; default PII masking for candidate emails and phone numbers.</li>
          </ul>
        </div>
      </div>`;
  }

  function navigateTo(page) {
    state.page = page;
    toggleMobileMenu(false);
    updateSidebarMeta();
    renderCurrentPage();
  }

  function renderCurrentPage() {
    const root = document.getElementById("page-root");
    updateSidebarMeta();
    switch (state.page) {
      case "dashboard": return renderDashboard(root);
      case "upload": return renderUpload(root);
      case "jd": return renderJobDescription(root);
      case "analysis": return renderAnalysis(root);
      case "ranking": return renderRanking(root);
      case "skillgap": return renderSkillGap(root);
      case "classification": return renderClassification(root);
      case "clustering": return renderClustering(root);
      case "profile": return renderProfile(root);
      case "about": return renderAbout(root);
      default: return renderDashboard(root);
    }
  }

  function renderShell() {
    const authEl = document.getElementById("auth-screen");
    const appEl = document.getElementById("app-shell");
    if (!state.user) {
      authEl.classList.remove("hidden");
      appEl.classList.add("hidden");
    } else {
      authEl.classList.add("hidden");
      appEl.classList.remove("hidden");
      renderCurrentPage();
    }
  }

  function bindGlobalEvents() {
    const tabLogin = document.getElementById("tab-login");
    const tabReg = document.getElementById("tab-register");
    const loginForm = document.getElementById("login-form");
    const regForm = document.getElementById("register-form");
    const authErr = document.getElementById("auth-error");

    function showAuthErr(msg) {
      if (!msg) {
        authErr.classList.add("hidden");
        authErr.textContent = "";
      } else {
        authErr.classList.remove("hidden");
        authErr.textContent = msg;
      }
    }

    tabLogin.onclick = () => {
      tabLogin.classList.add("active");
      tabReg.classList.remove("active");
      loginForm.classList.remove("hidden");
      regForm.classList.add("hidden");
      showAuthErr("");
    };
    tabReg.onclick = () => {
      tabReg.classList.add("active");
      tabLogin.classList.remove("active");
      regForm.classList.remove("hidden");
      loginForm.classList.add("hidden");
      showAuthErr("");
    };

    loginForm.onsubmit = async (e) => {
      e.preventDefault();
      showAuthErr("");
      try {
        const res = await apiFetch("/api/auth/login", {
          method: "POST",
          body: JSON.stringify({
            email_or_username: document.getElementById("login-ident").value,
            password: document.getElementById("login-password").value,
          }),
        });
        setAuthToken(res.token);
        state.user = res.user;
        await syncWorkspaceData();
        renderShell();
      } catch (err) {
        showAuthErr(err.message);
      }
    };

    document.getElementById("btn-demo-login").onclick = async () => {
      showAuthErr("");
      try {
        const res = await apiFetch("/api/auth/demo", { method: "POST" });
        setAuthToken(res.token);
        state.user = res.user;
        await syncWorkspaceData();
        renderShell();
      } catch (err) {
        showAuthErr(err.message);
      }
    };

    regForm.onsubmit = async (e) => {
      e.preventDefault();
      showAuthErr("");
      try {
        const res = await apiFetch("/api/auth/register", {
          method: "POST",
          body: JSON.stringify({
            full_name: document.getElementById("reg-name").value,
            username: document.getElementById("reg-username").value,
            email: document.getElementById("reg-email").value,
            password: document.getElementById("reg-password").value,
          }),
        });
        setAuthToken(res.token);
        state.user = res.user;
        await syncWorkspaceData();
        renderShell();
      } catch (err) {
        showAuthErr(err.message);
      }
    };

    document.getElementById("btn-logout").onclick = async () => {
      await apiFetch("/api/auth/logout", { method: "POST" });
      setAuthToken(null);
      state.user = null;
      state.resumes = [];
      state.bundle = null;
      renderShell();
    };

    document.querySelectorAll(".nav-item").forEach((btn) => {
      btn.onclick = () => navigateTo(btn.dataset.page);
    });

    document.getElementById("btn-menu-toggle").onclick = () => toggleMobileMenu(true);
    document.getElementById("btn-menu-close").onclick = () => toggleMobileMenu(false);
    document.getElementById("sidebar-backdrop").onclick = () => toggleMobileMenu(false);

    document.getElementById("btn-sidebar-run").onclick = () => runScreeningPipeline(3);
    document.getElementById("btn-mobile-run").onclick = () => runScreeningPipeline(3);
  }

  async function init() {
    bindGlobalEvents();
    try {
      const me = await apiFetch("/api/auth/me");
      state.user = me.user;
      await syncWorkspaceData();
    } catch (_) {
      state.user = null;
    }
    renderShell();
  }

  document.addEventListener("DOMContentLoaded", init);
})();
