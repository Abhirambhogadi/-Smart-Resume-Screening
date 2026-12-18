import React from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import Layout from "./components/Layout";
import ProtectedRoute from "./components/ProtectedRoute";
import { AuthProvider } from "./context/AuthContext";
import { WorkspaceProvider } from "./context/WorkspaceContext";
import AboutProjectPage from "./pages/AboutProjectPage";
import AuthPage from "./pages/AuthPage";
import CandidateProfilePage from "./pages/CandidateProfilePage";
import CandidateRankingPage from "./pages/CandidateRankingPage";
import ClassificationPage from "./pages/ClassificationPage";
import ClusteringPage from "./pages/ClusteringPage";
import DashboardPage from "./pages/DashboardPage";
import JobDescriptionPage from "./pages/JobDescriptionPage";
import ResumeAnalysisPage from "./pages/ResumeAnalysisPage";
import SkillGapAnalysisPage from "./pages/SkillGapAnalysisPage";
import UploadResumesPage from "./pages/UploadResumesPage";

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <WorkspaceProvider>
          <Routes>
            <Route path="/login" element={<AuthPage />} />
            <Route
              path="/"
              element={
                <ProtectedRoute>
                  <Layout />
                </ProtectedRoute>
              }
            >
              <Route index element={<DashboardPage />} />
              <Route path="upload" element={<UploadResumesPage />} />
              <Route path="jd" element={<JobDescriptionPage />} />
              <Route path="analysis" element={<ResumeAnalysisPage />} />
              <Route path="ranking" element={<CandidateRankingPage />} />
              <Route path="skill-gap" element={<SkillGapAnalysisPage />} />
              <Route path="classification" element={<ClassificationPage />} />
              <Route path="clustering" element={<ClusteringPage />} />
              <Route path="profile" element={<CandidateProfilePage />} />
              <Route path="about" element={<AboutProjectPage />} />
            </Route>
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </WorkspaceProvider>
      </AuthProvider>
    </BrowserRouter>
  );
}
