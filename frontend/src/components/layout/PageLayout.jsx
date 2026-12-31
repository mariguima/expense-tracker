import PageSkeleton from "./PageSkeleton.jsx";
import { Suspense, useEffect, useState } from "react";
import { Link, Navigate, NavLink, Outlet, useLocation } from "react-router-dom";
import Icon from "../Icon.jsx";
import Button from "../ui/Button.jsx";
import { loadProfile, saveAccountProfile, saveProfile, toProfilePayload } from "../../data/profileSettings.js";
import { getProfile, patchProfile } from "../../api/authApi.js";
import { clearLegacySession } from "../../api/authSession.js";

function PageContent({ page, loading, profile, updateProfile }) {
  const [navigationStart] = useState(() => performance.now());
  const skeleton = <PageSkeleton page={page} startedAt={navigationStart} />;
  return (
    <Suspense fallback={skeleton}>
      {loading ? skeleton : <Outlet context={{ profile, updateProfile, navigationStart }} />}
    </Suspense>
  );
}

export default function PageLayout() {
  const { pathname, key } = useLocation();
  const page = pathname.split("/").filter(Boolean).at(-1).toLowerCase();
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [profile, setProfile] = useState(loadProfile);
  const [loadState, setLoadState] = useState("loading");
  useEffect(() => {
    clearLegacySession();
    let active = true;
    getProfile().then((data) => {
      if (!active) return;
      setProfile(saveAccountProfile(data.user, data.financial_settings));
      setLoadState("ready");
    }).catch((error) => { if (active) setLoadState(error.response?.status === 401 ? "signed-out" : "error"); });
    return () => { active = false; };
  }, []);
  const updateProfile = async (nextProfile) => {
    const data = await patchProfile(toProfilePayload(nextProfile));
    const saved = { ...saveAccountProfile(data.user, data.financial_settings), photo: nextProfile.photo };
    saveProfile(saved);
    setProfile(saved);
  };
  if (loadState === "signed-out") return <Navigate to="/login" replace />;
  if (loadState === "error") return <div className="route-status" role="alert">Could not load your account. <Link to="/login">Sign in again</Link>.</div>;
  const displayName = `${profile.firstName} ${profile.lastName}`.trim();

  return (
    <div className={`app-shell${sidebarCollapsed ? " sidebar-collapsed" : ""}`}>
      <aside className="sidebar" id="app-sidebar">
        <div className="sidebar-header">
          <Button
            type="button"
            variant="secondary"
            className="sidebar-toggle"
            aria-label={sidebarCollapsed ? "Expand navigation" : "Collapse navigation"}
            aria-controls="app-sidebar"
            aria-expanded={!sidebarCollapsed}
            title={sidebarCollapsed ? "Expand navigation" : "Collapse navigation"}
            onClick={() => setSidebarCollapsed((collapsed) => !collapsed)}
          >
            <span className="toggle-lines" aria-hidden="true"><i /><i /><i /></span>
          </Button>
          <span className="sidebar-brand">Expense Tracker</span>
        </div>

        <nav className="side-nav" aria-label="Main navigation">
          <NavLink to="/dashboard" className={({ isActive }) => `nav-link${isActive ? " is-active" : ""}`}>
            <Icon name="grid" /><span>Overview</span>
          </NavLink>
          <NavLink to="/expenses" className={({ isActive }) => `nav-link${isActive ? " is-active" : ""}`}>
            <Icon name="receipt" /><span>Expenses</span>
          </NavLink>
        </nav>

        <div className="sidebar-bottom">
          <NavLink to="/profile" className={({ isActive }) => `profile-row profile-link${isActive ? " is-active" : ""}`} title="Account settings" aria-label={loadState === "ready" ? `Account settings for ${displayName}` : "Account settings"}>
            {loadState === "ready" ? <>
            <div className="avatar">{profile.photo ? <img src={profile.photo} alt="" /> : (profile.firstName?.charAt(0) || "M").toUpperCase()}</div>
            <div className="profile-copy"><strong>{displayName}</strong><span>Personal account</span></div>
            </> : <span aria-hidden="true" className="avatar" />}
          </NavLink>
        </div>
      </aside>

      <div className="app-main">
        <main className="page-content">
          <PageContent key={key} page={page} loading={loadState === "loading"} profile={profile} updateProfile={updateProfile} />
        </main>
      </div>
    </div>
  );
}
