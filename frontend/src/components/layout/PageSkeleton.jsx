import { useEffect, useState } from "react";
import "../../styles/skeleton.css";

const SHOW_AFTER_MS = 300;

function Shape({ width = "100%", height = 10, className = "" }) {
  return <span className={`skeleton-shape ${className}`} style={{ width, height }} />;
}

function Dashboard() {
  return <>
    <div className="dashboard-period-row skeleton-toolbar">
      {[0, 1, 2, 3].map(tab => <Shape key={tab} width="6%" />)}
      <Shape className="skeleton-end" width="10%" />
    </div>
    <div className="dashboard-top-grid">
      <div className="panel skeleton-card">
        <div className="skeleton-row"><Shape width="24%" height={15} /><Shape className="skeleton-end" width="12%" /></div>
        <Shape width="18%" />
        <Shape className="skeleton-surface skeleton-grow" height={245} />
      </div>
      <div className="dashboard-stats-column">
        {[0, 1, 2, 3].map(index => <div key={index} className="panel skeleton-card">
          <Shape width="24%" /><Shape width="36%" height={21} />
          {index === 1 && <Shape height={6} />}
        </div>)}
      </div>
    </div>
    <div className="dashboard-bottom-grid">
      <div className="panel skeleton-card">
        <Shape width="23%" height={15} />
        <div className="skeleton-donut"><Shape className="skeleton-ring" width={140} height={140} /></div>
        {Array.from({ length: 6 }, (_, index) => <div key={index} className="skeleton-row skeleton-legend">
          <Shape width={10} /><Shape width="18%" /><Shape className="skeleton-end" width="10%" />
        </div>)}
      </div>
      <div className="panel skeleton-card">
        <div className="skeleton-row"><Shape width="17%" height={15} /><Shape className="skeleton-end" width="18%" height={19} /></div>
        <Shape width="25%" /><Shape width="29%" height={23} />
        {[0, 1].map(index => <div className="skeleton-savings-block" key={index}>
          <Shape width="26%" /><Shape height={12} />
        </div>)}
      </div>
    </div>
  </>;
}

function Expenses() {
  return <div className="expenses-layout">
    <div className="panel skeleton-card skeleton-form">
      {[48, 48, 82].map((height, index) => <div className="skeleton-field" key={index}>
        <Shape width="42%" height={15} /><Shape className="skeleton-surface" height={height} />
      </div>)}
      <Shape className="skeleton-form-action" height={39} />
    </div>
    <div className="panel skeleton-card skeleton-list">
      <div className="skeleton-row"><Shape className="skeleton-surface" width="45%" height={36} /><Shape className="skeleton-surface" width="20%" height={36} /></div>
      {Array.from({ length: 6 }, (_, index) => <div className="skeleton-expense-row" key={index}>
        <Shape width="83%" height={14} /><Shape width="66%" height={14} /><Shape width="65%" height={14} /><Shape width="74%" height={14} />
      </div>)}
      <div className="skeleton-row"><Shape width="12%" /><Shape className="skeleton-end" width="16%" height={24} /></div>
    </div>
  </div>;
}

function Account() {
  return <div className="skeleton-settings">
    <div className="settings-card">
      <Shape width="18%" height={20} />
      <div className="settings-photo-row"><Shape className="skeleton-avatar" width={76} height={76} /><Shape width="15%" height={33} /></div>
      <div className="settings-profile-fields">
        <div className="settings-two-columns"><Shape className="skeleton-surface" height={48} /><Shape className="skeleton-surface" height={48} /></div>
        <Shape className="skeleton-surface" height={48} />
      </div>
      <div className="settings-google-row"><Shape width="22%" height={20} /><Shape width="8%" /></div>
    </div>
    <div className="settings-card">
      <Shape width="19%" height={20} />
      <div className="settings-finance-columns">
        {[0, 1, 2, 3].map(index => <Shape key={index} className="skeleton-surface" height={54} />)}
      </div>
      <div className="settings-google-row skeleton-actions"><Shape width="12%" height={32} /><Shape width="12%" height={32} /></div>
    </div>
  </div>;
}

const screens = {
  dashboard: { Content: Dashboard, label: "dashboard", className: "dashboard-redesign" },
  expenses: { Content: Expenses, label: "expenses", className: "expenses-page" },
  profile: { Content: Account, label: "account settings", className: "settings-page" },
};

export default function PageSkeleton({ page, startedAt }) {
  // Later loading stages inherit the original deadline. In-page refreshes start a new one.
  const [deadline] = useState(() => (startedAt ?? performance.now()) + SHOW_AFTER_MS);
  const [visible, setVisible] = useState(() => performance.now() >= deadline);

  useEffect(() => {
    if (visible) return;
    const timer = window.setTimeout(() => setVisible(true), Math.max(0, deadline - performance.now()));
    return () => window.clearTimeout(timer);
  }, [deadline, visible]);

  if (!visible) return null;
  const { Content, label, className } = screens[page];
  return <>
    <span className="sr-only" role="status">Loading {label}…</span>
    <div className={className} aria-hidden="true">
      <div className="app-page-title"><Shape width={page === "expenses" ? "40%" : "27%"} height={24} />
        {page === "expenses" && <Shape width="9%" height={24} />}
      </div>
      <Content />
    </div>
  </>;
}
