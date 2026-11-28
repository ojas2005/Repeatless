import { motion } from "motion/react";
import { BlurFade, AppIcon } from "./ui";
import { IdentityIcon } from "./Identity";
import { ArrowUpRight, Pause, Play, Plus, ShieldCheck } from "lucide-react";

const navigation = [
  ["Discover", "discover"],
  ["Automations", "automations"],
  ["Run history", "history"],
  ["Connections", "connections"],
];

function Brand({ navigate, mobile = false }) {
  return (
    <a
      href="#discover"
      className={`brand ${mobile ? "mobile-brand" : ""}`}
      aria-label="Repeatless home"
      onClick={(event) => {
        event.preventDefault();
        navigate("Discover");
      }}
    >
      <span className="brand-mark">
        <IdentityIcon size={30} />
      </span>
      <span className="brand-word">repeatless</span>
    </a>
  );
}

export function Sidebar({
  view,
  navigate,
  data,
  onHelp,
  theme,
  setTheme,
  collapsed,
}) {
  const pending =
    data?.runs.filter((run) => run.status === "pending").length || 0;
  const connected = data?.connections.filter((app) => app.connected) || [];
  return (
    <aside className="sidebar" aria-label="Workspace sidebar">
      <div className="sidebar-brand">
        <Brand navigate={navigate} />
      </div>
      <nav aria-label="Main navigation">
        <span className="nav-section-label">Your work</span>
        {navigation.map(([item, icon]) => (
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
                transition={{ duration: 0.2, ease: [0.2, 0.8, 0.2, 1] }}
              />
            )}
            <IdentityIcon name={icon} size={24} />
            <span className="nav-copy">
              <strong>{item}</strong>
            </span>
            {item === "Discover" && <b>{data?.patterns.length || 0}</b>}
            {item === "Run history" && pending > 0 && <b>{pending}</b>}
          </button>
        ))}
      </nav>
      <div className="sidebar-bottom">
        <button
          className="sidebar-connections"
          onClick={() => navigate("Connections")}
        >
          <span className="sidebar-apps">
            {connected.map((app) => (
              <AppIcon key={app.id} app={app.id} small />
            ))}
          </span>
          <span>{connected.length} apps connected</span>
          <ArrowUpRight size={15} />
        </button>
        <div className="sidebar-assurance">
          <ShieldCheck size={17} />
          <span>You approve every automation</span>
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
          <IdentityIcon name="help" size={18} />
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
          <Brand mobile navigate={navigate} />
          <span className="breadcrumb-divider" aria-hidden="true">
            /
          </span>
          <strong className="breadcrumb-current">{view}</strong>
        </div>
        <div className="topbar-right">
          <span className="refresh-time" role="status">
            {refreshing
              ? "Refreshing activity…"
              : updatedAt
                ? `Updated at ${updatedAt.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}`
                : "Activity overview"}
          </span>
          <div className="toolbar-tools">
            <button
              className="icon-button refresh-workspace"
              aria-label="Refresh workspace"
              title="Refresh workspace"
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
        </div>
      </header>
      {data?.paused && (
        <div className="pause-banner" role="status">
          <Pause size={16} />
          All automations are paused. Resume to continue reviewing runs.
        </div>
      )}
    </>
  );
}

const copy = {
  Discover: "Routines found in the last 30 days of activity in your apps.",
  Automations:
    "Recipes you approved, and whether they run in shadow or live mode.",
  "Run history":
    "Every proposed and completed run. Confirm, dismiss or undo here.",
  Connections: "The apps Repeatless reads activity from.",
};

export function PageTitle({ view, onCreate, paused, busy, togglePause }) {
  return (
    <BlurFade className="page-title">
      <div>
        <h1>{view}</h1>
        <p>{copy[view]}</p>
      </div>
      <div className="page-actions">
        <button
          className={`button pause-button ${paused ? "paused" : ""}`}
          disabled={busy}
          onClick={togglePause}
        >
          {paused ? <Play size={15} /> : <Pause size={15} />}
          {paused ? "Resume all" : "Pause all"}
        </button>
        <button className="button primary" onClick={onCreate}>
          <Plus size={17} />
          Create with chat
        </button>
      </div>
    </BlurFade>
  );
}
