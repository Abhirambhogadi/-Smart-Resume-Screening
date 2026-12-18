import axios from "axios";

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || "").replace(/\/$/, "");
const TOKEN_KEY = "srss_token";

export function getStoredToken() {
  return sessionStorage.getItem(TOKEN_KEY);
}

export function setStoredToken(token) {
  if (token) {
    sessionStorage.setItem(TOKEN_KEY, token);
  } else {
    sessionStorage.removeItem(TOKEN_KEY);
  }
}

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  withCredentials: true,
  timeout: 60000,
});

apiClient.interceptors.request.use((config) => {
  const token = getStoredToken();
  if (token && !config.headers.Authorization) {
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
    if (status === 401 && !reqUrl.includes("/api/auth/") && unauthorizedHandler) {
      setStoredToken(null);
      unauthorizedHandler();
    }
    const detail =
      error?.response?.data?.detail ||
      error?.message ||
      "Unexpected network error occurred.";
    return Promise.reject(new Error(detail));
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
