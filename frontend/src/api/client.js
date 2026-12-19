import axios from "axios";

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || "")
  .replace(/\/+$/, "")
  .replace(/\/api$/, "");
const TOKEN_KEY = "srss_token";
const REMEMBER_KEY = "srss_remember_me";
const PUBLIC_AUTH_PATHS = new Set([
  "/api/auth/login",
  "/api/auth/register",
  "/api/auth/demo",
  "/api/health",
]);

export function getStoredRememberMe() {
  try {
    return localStorage.getItem(REMEMBER_KEY) !== "0";
  } catch {
    return true;
  }
}

export function getStoredToken() {
  try {
    return localStorage.getItem(TOKEN_KEY) || sessionStorage.getItem(TOKEN_KEY);
  } catch {
    return null;
  }
}

export function setStoredToken(token, rememberMe = getStoredRememberMe()) {
  try {
    if (token) {
      localStorage.setItem(REMEMBER_KEY, rememberMe ? "1" : "0");
      if (rememberMe) {
        localStorage.setItem(TOKEN_KEY, token);
        sessionStorage.removeItem(TOKEN_KEY);
      } else {
        sessionStorage.setItem(TOKEN_KEY, token);
        localStorage.removeItem(TOKEN_KEY);
      }
    } else {
      localStorage.removeItem(TOKEN_KEY);
      sessionStorage.removeItem(TOKEN_KEY);
      localStorage.removeItem(REMEMBER_KEY);
    }
  } catch {
    // Ignore storage quota / privacy mode errors cleanly; HttpOnly cookie remains active.
  }
}

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  withCredentials: true,
  timeout: 60000,
});

apiClient.interceptors.request.use((config) => {
  const token = getStoredToken();
  const reqPath = (config.url || "").split("?")[0];
  if (token && !PUBLIC_AUTH_PATHS.has(reqPath) && !config.headers.Authorization) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

let unauthorizedHandler = null;
export function registerUnauthorizedHandler(fn) {
  unauthorizedHandler = fn;
}

apiClient.interceptors.response.use(
  (response) => response,
  (error) => {
    const status = error?.response?.status;
    const reqUrl = error?.config?.url || "";
    const reqAuth = error?.config?.headers?.Authorization || "";
    const currentToken = getStoredToken();
    const sentSameToken =
      !currentToken || !reqAuth || reqAuth === `Bearer ${currentToken}`;

    if (
      status === 401 &&
      !reqUrl.includes("/api/auth/") &&
      sentSameToken &&
      unauthorizedHandler
    ) {
      setStoredToken(null);
      unauthorizedHandler();
    }
    const rawDetail = error?.response?.data?.detail;
    let detail = error?.message || "Unexpected network error occurred.";
    if (Array.isArray(rawDetail)) {
      detail = rawDetail
        .map((item) => (typeof item === "string" ? item : item?.msg || JSON.stringify(item)))
        .join(" ");
    } else if (typeof rawDetail === "string" && rawDetail.trim()) {
      detail = rawDetail;
    }
    const wrapped = new Error(detail);
    wrapped.status = status || 0;
    return Promise.reject(wrapped);
  }
);

export const api = {
  health: () => apiClient.get("/api/health").then((r) => r.data),
  me: () => apiClient.get("/api/auth/me").then((r) => r.data),
  login: (payload) => apiClient.post("/api/auth/login", payload).then((r) => r.data),
  register: (payload) => apiClient.post("/api/auth/register", payload).then((r) => r.data),
  demoLogin: () => apiClient.post("/api/auth/demo").then((r) => r.data),
  logout: () => apiClient.post("/api/auth/logout").then((r) => r.data),

  getDashboard: () => apiClient.get("/api/dashboard").then((r) => r.data),
  listResumes: (revealPii = false) =>
    apiClient.get("/api/resumes", { params: { reveal_pii: revealPii } }).then((r) => r.data),
  uploadResumes: (files) => {
    const fd = new FormData();
    files.forEach((f) => fd.append("files", f));
    return apiClient
      .post("/api/resumes/upload", fd, {
        headers: { "Content-Type": "multipart/form-data" },
      })
      .then((r) => r.data);
  },
  loadSampleResumes: () => apiClient.post("/api/resumes/load-samples").then((r) => r.data),
  clearResumes: () => apiClient.delete("/api/resumes").then((r) => r.data),

  listJdTemplates: () => apiClient.get("/api/jd/templates").then((r) => r.data),
  getJd: () => apiClient.get("/api/jd").then((r) => r.data),
  updateJd: (payload) => apiClient.put("/api/jd", payload).then((r) => r.data),

  listJobs: () => apiClient.get("/api/jobs").then((r) => r.data),
  createJob: (payload) => apiClient.post("/api/jobs", payload).then((r) => r.data),
  updateJob: (jobId, payload) =>
    apiClient.put(`/api/jobs/${jobId}`, payload).then((r) => r.data),
  selectJob: (jobId) => apiClient.post(`/api/jobs/${jobId}/select`).then((r) => r.data),
  deleteJob: (jobId) => apiClient.delete(`/api/jobs/${jobId}`).then((r) => r.data),

  scoreResumes: (payload = {}) =>
    apiClient.post("/api/score", payload).then((r) => r.data),
  checkEligibility: (payload = {}) =>
    apiClient.post("/api/eligibility/check", payload).then((r) => r.data),
  getJobRecommendations: (payload = {}) =>
    apiClient.post("/api/recommendations", payload).then((r) => r.data),
  getReport: () => apiClient.get("/api/reports").then((r) => r.data),
  getSettings: () => apiClient.get("/api/settings").then((r) => r.data),
  updateSettings: (payload) =>
    apiClient.put("/api/settings", payload).then((r) => r.data),

  runScreening: (payload) => apiClient.post("/api/screening/run", payload).then((r) => r.data),
  getLatestScreening: () => apiClient.get("/api/screening/latest").then((r) => r.data),
  recluster: (nClusters) =>
    apiClient.post("/api/screening/recluster", { n_clusters: nClusters }).then((r) => r.data),
  evaluateClassifier: (cvFolds) =>
    apiClient.post("/api/classification/evaluate", { cv_folds: cvFolds }).then((r) => r.data),
  updateCandidateReview: (resumeId, payload) =>
    apiClient.put(`/api/candidates/${encodeURIComponent(resumeId)}/review`, payload).then((r) => r.data),

  fetchChartBlobUrl: async (chartType, version) => {
    const resp = await apiClient.get(`/api/charts/${chartType}`, {
      params: { v: version },
      responseType: "blob",
    });
    return URL.createObjectURL(resp.data);
  },
  downloadRankingCsv: async (revealPii = false) => {
    const resp = await apiClient.get("/api/export/csv", {
      params: { reveal_pii: revealPii },
      responseType: "blob",
    });
    const url = URL.createObjectURL(resp.data);
    const link = document.createElement("a");
    link.href = url;
    link.download = "candidate_rankings.csv";
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
  },
};
