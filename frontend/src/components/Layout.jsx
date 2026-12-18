import React, { useState } from "react";
import { NavLink, Outlet } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { useWorkspace } from "../context/WorkspaceContext";

const NAV_ITEMS = [
  { to: "/", label: "1. Home / Dashboard", end: true },
  { to: "/upload", label: "2. Upload Resumes" },
  { to: "/jd", label: "3. Job Description" },
  { to: "/analysis", label: "4. Resume Analysis" },
  { to: "/ranking", label: "5. Candidate Ranking" },
  { to: "/skill-gap", label: "6. Skill Gap Analysis" },
  { to: "/classification", label: "7. Resume Classification" },
  { to: "/clustering", label: "8. Resume Clustering" },
  { to: "/profile", label: "9. Candidate Profile" },
  { to: "/about", label: "10. About Project" },
];

export default function Layout() {
  const { user, logout } = useAuth();
  const { resumes, jd, progress, toast, runScreening, showToast } = useWorkspace();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [desktopCollapsed, setDesktopCollapsed] = useState(false);

  const handleRunScreening = async () => {
    if (!resumes.length) {
      showToast("Upload or load resumes before running screening.", true);
      return;
    }
    try {
      await runScreening(3);
    } catch (_) {
      // toast already handled in context
    }
  };

  return (
    <div className={`app-shell ${desktopCollapsed ? "sidebar-collapsed" : ""}`}>
      {/* Mobile / Collapse Top Bar */}
      <header className="topbar">
        <div className="topbar-left">
          <button
            className="icon-btn"
            type="button"
            aria-label="Toggle Navigation Menu"
            aria-expanded={sidebarOpen || !desktopCollapsed}
            onClick={() => {
              if (window.innerWidth <= 768) {
                setSidebarOpen((v) => !v);
              } else {
                setDesktopCollapsed((v) => !v);
              }
            }}
          >
            &#9776;
          </button>
          <span className="topbar-title">Smart Resume Screening System</span>
        </div>
        <div className="topbar-right">
          <span className="topbar-user desktop-only">
            {user?.full_name} ({user?.email})
          </span>
          <button
            className="btn btn-sm btn-accent"
            type="button"
            onClick={handleRunScreening}
          >
            Run Screening
          </button>
        </div>
      </header>

      <div className="shell-body">
        {sidebarOpen ? (
          <div
            className="sidebar-backdrop"
            onClick={() => setSidebarOpen(false)}
          />
        ) : null}

        <aside
          className={`sidebar ${sidebarOpen ? "open" : ""} ${
            desktopCollapsed ? "collapsed" : ""
          }`}
          aria-label="Main Navigation"
        >
          <div className="sidebar-header">
            <div>
              <h2>Smart Resume Screening</h2>
              <span className="sidebar-subtitle">NLP &amp; Machine Learning</span>
            </div>
            <button
              className="icon-btn mobile-only"
              type="button"
              aria-label="Close Menu"
              onClick={() => setSidebarOpen(false)}
            >
              &times;
            </button>
          </div>

          <nav className="nav-list">
            {NAV_ITEMS.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                onClick={() => setSidebarOpen(false)}
                className={({ isActive }) =>
                  `nav-item ${isActive ? "active" : ""}`
                }
              >
                {item.label}
              </NavLink>
            ))}
          </nav>

          <div className="sidebar-footer">
            <div className="sidebar-status">
              <div>
                Resumes: <strong>{resumes.length}</strong>
              </div>
              <div>
                Role: <strong>{jd?.job_title || "Not Set"}</strong>
              </div>
            </div>
            <button
              className="btn btn-accent btn-full"
              type="button"
              onClick={handleRunScreening}
            >
              Run / Refresh Screening
            </button>
            <div className="user-chip">
              <div className="user-meta">
                <strong>{user?.full_name || "Recruiter"}</strong>
                <span>{user?.email || ""}</span>
              </div>
              <button
                className="btn btn-sm btn-ghost"
                type="button"
                onClick={logout}
              >
                Sign Out
              </button>
            </div>
          </div>
        </aside>

        <main className="main-content">
          {toast ? (
            <div
              className={`toast ${toast.isError ? "error" : ""}`}
              role="status"
              aria-live="polite"
            >
              {toast.message}
            </div>
          ) : null}

          {progress.visible ? (
            <div className="progress-panel">
              <div className="progress-text">{progress.label}</div>
              <div className="progress-track">
                <div
                  className="progress-fill"
                  style={{ width: `${progress.pct}%` }}
                />
              </div>
            </div>
          ) : null}

          <section className="page-root">
            <Outlet />
          </section>
        </main>
      </div>
    </div>
  );
}
