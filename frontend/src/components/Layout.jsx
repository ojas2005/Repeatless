import { motion } from "motion/react";
import {
  ArrowUpRight,
  ChevronRight,
  CircleHelp,
  History,
  Layers3,
  Pause,
  Play,
  ShieldCheck,
  Sparkles,
  Workflow,
  RefreshCw,
} from "lucide-react";
const navigation = [
  ["Discover", Sparkles],
  ["Automations", Workflow],
  ["Run history", History],
  ["Connections", Layers3],
];
export function Sidebar({ view, navigate, data, onHelp }) {
  const pending = data?.runs.filter((r) => r.status === "pending").length || 0;
  return (
    <aside className="sidebar">
      <a
        href="#"
        className="brand"
        onClick={(e) => {
          e.preventDefault();
          navigate("Discover");
        }}
      >
        <span className="brand-mark">
          <Workflow size={22} />
        </span>
        repeatless<span className="brand-period">.</span>
      </a>
      <div className="nav-label">YOUR WORKSPACE</div>
      <nav aria-label="Main navigation">
        {navigation.map(([item, Icon]) => (
          <button
            key={item}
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
            <Icon size={19} />
            <span>{item}</span>
            {item === "Discover" && <b>{data?.patterns.length || 0}</b>}
            {item === "Run history" && pending > 0 && <b>{pending}</b>}
          </button>
        ))}
      </nav>
      <div className="sidebar-bottom">
        <div className="trust-note">
          <span>
            <ShieldCheck size={20} />
          </span>
          <strong>Designed for your control</strong>
          <p>
            Every pattern has evidence.
            <br />
            Every action needs approval.
          </p>
        </div>
        <button className="help-link" onClick={onHelp}>
          <CircleHelp size={18} />
          How Repeatless works
          <ArrowUpRight size={15} />
        </button>
        <div className="sidebar-wordmark">LESS BUSYWORK. MORE YOU.</div>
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
}) {
  return (
    <>
      <header className="topbar">
        <div className="breadcrumb">
          <Workflow size={16} />
          <ChevronRight size={13} />
          <strong>{view}</strong>
        </div>
        <div className="topbar-right">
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
            <RefreshCw size={16} className={refreshing ? "spin" : undefined} />
          </button>
          {data && (
            <span className="source-count">
              <span />
              {data.connections.filter((c) => c.connected).length} sources
              available
            </span>
          )}
          <button
            className={`button pause-button ${data?.paused ? "paused" : ""}`}
            disabled={busy || !data}
            onClick={togglePause}
          >
            {data?.paused ? <Play size={14} /> : <Pause size={14} />}{" "}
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
  Discover: [
    "DISCOVER YOUR FLOW",
    "Less on repeat. More in reach.",
    "Turn the routines in your work into time for what’s next.",
  ],
  Automations: [
    "YOUR AUTOMATIONS",
    "A calmer way to get things done.",
    "Manage the recipes you’ve reviewed and approved.",
  ],
  "Run history": [
    "ACTIVITY & OVERSIGHT",
    "Every action. In the open.",
    "Review proposed actions and follow every run from start to finish.",
  ],
  Connections: [
    "YOUR CONNECTED TOOLS",
    "Good work starts connected.",
    "Manage the activity that helps Repeatless find your routines.",
  ],
};
export function PageTitle({ view }) {
  const [label, title, description] = copy[view];
  return (
    <div className="page-title">
      <div>
        <div className="eyebrow">
          <span />
          {label}
        </div>
        <h1>{title}</h1>
        <p>{description}</p>
      </div>
      {view === "Discover" && (
        <span className="date-range">30-day history</span>
      )}
    </div>
  );
}
