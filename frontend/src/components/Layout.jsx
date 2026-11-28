import { motion } from "motion/react";
import { BlurFade } from "./ui";
import { IdentityIcon, OrbitArtwork } from "./Identity";
import { ArrowUpRight, ChevronRight, Pause, Play } from "lucide-react";

const navigation = [
  ["Discover", "discover", "Find your next flow"],
  ["Automations", "automations", "Put routines to work"],
  ["Run history", "history", "Follow every action"],
  ["Connections", "connections", "Bring your tools together"],
];
export function Sidebar({
  view,
  navigate,
  data,
  onHelp,
  theme,
  setTheme,
  collapsed,
}) {
  const pending = data?.runs.filter((r) => r.status === "pending").length || 0;
  return (
    <aside className="sidebar" aria-label="Workspace sidebar">
      <a
        href="#"
        className="brand"
        aria-label="Repeatless home"
        onClick={(e) => {
          e.preventDefault();
          navigate("Discover");
        }}
      >
        <span className="brand-mark">
          <IdentityIcon size={32} />
        </span>
        <span className="brand-word">
          repeatless<span className="brand-period">/</span>
        </span>
      </a>
      <div className="navigation-label">
        <span>WORKSPACE</span>
        <span>01 — 04</span>
      </div>
      <nav aria-label="Main navigation">
        {navigation.map(([item, icon, description], index) => (
          <button
            key={item}
            aria-label={item}
            title={collapsed ? item : undefined}
            aria-current={view === item ? "page" : undefined}
            className={`nav-item ${view === item ? "active" : ""}`}
            onClick={() => navigate(item)}
          >
            {view === item && (
              <motion.span
                className="nav-indicator"
                layoutId="navigation"
                transition={{ type: "spring", stiffness: 400, damping: 35 }}
              />
            )}
            <IdentityIcon name={icon} size={27} />
            <span className="nav-copy">
              <strong>{item}</strong>
              <small>{description}</small>
            </span>
            {item === "Discover" ? (
              <b>{data?.patterns.length || 0}</b>
            ) : item === "Run history" && pending > 0 ? (
              <b>{pending}</b>
            ) : (
              <span className="nav-number">0{index + 1}</span>
            )}
          </button>
        ))}
      </nav>
      <div className="sidebar-bottom">
        <div className="sidebar-signal">
          <OrbitArtwork />
          <div>
            <span className={`signal-dot ${data?.paused ? "paused" : ""}`} />
            <strong>
              {!data
                ? "Loading workspace"
                : data.paused
                  ? "Automations paused"
                  : "Ready for your review"}
            </strong>
          </div>
          <p>
            {pending
              ? `${pending} ${pending === 1 ? "run needs" : "runs need"} your attention.`
              : "Your next flow starts here."}
          </p>
        </div>
        <div className="theme-picker" role="group" aria-label="Color theme">
          {[
            ["light", "sun", "Light"],
            ["dark", "moon", "Dark"],
            ["system", "system", "Auto"],
          ].map(([value, icon, label]) => (
            <button
              key={value}
              aria-label={`${label} theme`}
              aria-pressed={theme === value}
              onClick={() => setTheme(value)}
              title={
                label === "Auto" ? "Follow system appearance" : `${label} theme`
              }
            >
              <IdentityIcon name={icon} size={17} />
              <span>{label}</span>
            </button>
          ))}
        </div>
        <button className="help-link" onClick={onHelp}>
          <IdentityIcon name="help" size={19} />
          <span>Quick guide</span>
          <ArrowUpRight size={15} />
        </button>
      </div>
    </aside>
  );
}
export function Topbar({
  view,
  data,
  busy,
  togglePause,
  refreshing,
  onRefresh,
  updatedAt,
  resolvedTheme,
  setTheme,
  collapsed,
  setCollapsed,
  navigate,
}) {
  return (
    <>
      <header className="topbar">
        <div className="breadcrumb">
          <button
            className="icon-button rail-toggle"
            aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
            aria-expanded={!collapsed}
            onClick={() => setCollapsed(!collapsed)}
            title={collapsed ? "Expand sidebar" : "Collapse sidebar"}
          >
            <IdentityIcon name="rail" size={21} />
          </button>
          <span className="mobile-brand">
            <IdentityIcon size={26} />
          </span>
          <span className="breadcrumb-parent">Workspace</span>
          <ChevronRight className="breadcrumb-divider" size={12} />
          <strong>{view}</strong>
        </div>
        <div className="topbar-right">
          {data && (
            <button
              className="source-count"
              onClick={() => navigate("Connections")}
              title="View activity sources"
            >
              <span className="source-orbits">
                <i />
                <i />
                <i />
              </span>
              {data.connections.filter((c) => c.connected).length} sources
            </button>
          )}
          <div className="toolbar-tools">
            <button
              className="icon-button refresh-workspace"
              aria-label="Refresh workspace"
              title={
                updatedAt
                  ? `Last refreshed at ${updatedAt.toLocaleTimeString()}`
                  : "Refresh workspace"
              }
              disabled={busy || refreshing}
              onClick={onRefresh}
            >
              <IdentityIcon
                name="refresh"
                size={20}
                className={refreshing ? "spin" : undefined}
              />
            </button>
            <button
              className="icon-button theme-toggle"
              aria-label={`Switch to ${resolvedTheme === "dark" ? "light" : "dark"} mode`}
              title={`Switch to ${resolvedTheme === "dark" ? "light" : "dark"} mode`}
              onClick={() =>
                setTheme(resolvedTheme === "dark" ? "light" : "dark")
              }
            >
              <IdentityIcon
                name={resolvedTheme === "dark" ? "sun" : "moon"}
                size={21}
              />
            </button>
          </div>
          <button
            className={`button pause-button ${data?.paused ? "paused" : ""}`}
            disabled={busy || !data}
            onClick={togglePause}
          >
            {data?.paused ? <Play size={13} /> : <Pause size={13} />}
            {data?.paused ? "Resume all" : "Pause all"}
          </button>
        </div>
      </header>
      {data?.paused && (
        <div className="pause-banner">
          <Pause size={16} />
          All automations are paused. Resume to continue reviewing runs.
        </div>
      )}
    </>
  );
}
const copy = {
  Discover:
    "Routines found in the last 30 days of activity across your connected apps.",
  Automations:
    "Recipes you approved, and whether they run in shadow or live mode.",
  "Run history":
    "Every proposed and completed run. Confirm, dismiss or undo from here.",
  Connections: "The apps Repeatless reads activity from.",
};
export function PageTitle({ view, onCreate }) {
  return (
    <BlurFade className="page-title">
      <div>
        <h1>{view}</h1>
        <p>{copy[view]}</p>
      </div>
      <div className="page-actions">
        {view === "Discover" && (
          <span className="date-range">Last 30 days</span>
        )}
        <button className="button primary" onClick={onCreate}>
          Create with chat <IdentityIcon name="automations" size={18} />
        </button>
      </div>
    </BlurFade>
  );
}
