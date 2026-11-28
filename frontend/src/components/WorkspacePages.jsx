import { useState } from "react";
import { motion } from "motion/react";
import {
  ArrowRight,
  Check,
  CheckCheck,
  Clock3,
  History,
  Pause,
  Play,
  Plus,
  RotateCcw,
  Send,
  ShieldCheck,
  Trash2,
  Unplug,
  Workflow,
} from "lucide-react";
import { AppFlow, AppIcon, Empty, Status } from "./ui";
import { actionLabel, date, request } from "../lib/format";
export function Automations({
  data,
  busy,
  act,
  navigate,
  openPattern,
  openApproval,
  replay,
  setDeleteApp,
}) {
  const active = data.patterns.filter((p) => p.status === "shadow").length;
  const pending = data.runs.filter((r) => r.status === "pending").length;
  return (
    <>
      <div className="section-heading">
        <h2>
          Your recipes{" "}
          <span className="count-pill">{active} in shadow mode</span>
        </h2>
        <button className="button" onClick={() => navigate("Discover")}>
          Discover patterns
          <ArrowRight size={15} />
        </button>
      </div>
      <div className="automation-list">
        {data.patterns
          .filter((p) => p.status !== "draft")
          .map((p) => (
            <motion.article
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              className="automation-row"
              key={p.id}
            >
              <AppFlow apps={p.apps} />
              <div className="grow">
                <h3>{p.name}</h3>
                <p>
                  Version {p.version} · Every run requires your confirmation
                </p>
              </div>
              <Status value={p.status} />
              <button className="button" onClick={() => openPattern(p)}>
                Review
              </button>
              {p.status === "shadow" ? (
                <>
                  <button
                    className="icon-button"
                    aria-label={`Pause ${p.name}`}
                    disabled={busy}
                    onClick={() =>
                      act(
                        () => request(`/patterns/${p.id}/pause`, "POST"),
                        "Recipe paused.",
                      )
                    }
                  >
                    <Pause size={17} />
                  </button>
                  <button
                    className="button primary"
                    disabled={busy || data.paused}
                    onClick={() => replay(p)}
                  >
                    <Play size={14} />
                    Try a replay
                  </button>
                </>
              ) : (
                <button
                  className="button primary"
                  disabled={data.paused}
                  onClick={() => openApproval(p)}
                >
                  Review approval
                </button>
              )}
            </motion.article>
          ))}
      </div>
      {!data.patterns.some((p) => p.status !== "draft") && (
        <Empty
          title="Your first automation is waiting"
          text="Explore a pattern and approve its recipe in shadow mode. You’ll review every proposed run."
          icon={Workflow}
          action={
            <button
              className="button primary"
              onClick={() => navigate("Discover")}
            >
              Explore patterns <ArrowRight size={15} />
            </button>
          }
        />
      )}
      <ScheduledEmails data={data} busy={busy} act={act} />
      <div className="info-strip">
        <ShieldCheck size={18} />
        Historical replays are simulated. Every shadow-mode proposal needs your
        confirmation.
      </div>
    </>
  );
}

function ScheduledEmails({ data, busy, act }) {
  const [to, setTo] = useState("");
  const [time, setTime] = useState("19:00");
  const gmailLive = data.connections.some((c) => c.id === "gmail" && c.live);
  const create = (e) => {
    e.preventDefault();
    act(
      () =>
        request("/schedules", "POST", {
          to,
          time,
          timezone: Intl.DateTimeFormat().resolvedOptions().timeZone,
        }).then(() => setTo("")),
      `Daily summary scheduled for ${time}.`,
    );
  };
  return (
    <section className="schedules">
      <div className="section-heading">
        <h2>Scheduled emails</h2>
      </div>
      <div className="automation-list">
        {data.schedules.map((s) => (
          <article className="automation-row" key={s.id}>
            <AppFlow apps={["gmail"]} />
            <div className="grow">
              <h3>Daily summary to {s.to}</h3>
              <p>
                Every day at {s.time} ({s.timezone}) · sent from your Gmail
              </p>
            </div>
            <Status value={s.status === "active" ? "live" : "paused"} />
            <button
              className="button"
              disabled={busy || data.paused}
              onClick={() =>
                act(
                  () => request(`/schedules/${s.id}/send-now`, "POST"),
                  `Summary sent to ${s.to}.`,
                )
              }
            >
              <Send size={14} />
              Send now
            </button>
            <button
              className="icon-button"
              aria-label={
                s.status === "active" ? "Pause schedule" : "Resume schedule"
              }
              disabled={busy}
              onClick={() =>
                act(
                  () =>
                    request(
                      `/schedules/${s.id}/${s.status === "active" ? "pause" : "resume"}`,
                      "POST",
                    ),
                  s.status === "active"
                    ? "Schedule paused."
                    : "Schedule resumed.",
                )
              }
            >
              {s.status === "active" ? <Pause size={17} /> : <Play size={17} />}
            </button>
            <button
              className="icon-button"
              aria-label="Delete schedule"
              disabled={busy}
              onClick={() =>
                act(
                  () => request(`/schedules/${s.id}`, "DELETE"),
                  "Schedule deleted.",
                )
              }
            >
              <Trash2 size={16} />
            </button>
          </article>
        ))}
      </div>
      {gmailLive ? (
        <form className="schedule-form" onSubmit={create}>
          <label>
            Send a daily summary to
            <input
              type="email"
              required
              placeholder="name@example.com"
              value={to}
              onChange={(e) => setTo(e.target.value)}
            />
          </label>
          <label>
            at
            <input
              type="time"
              required
              value={time}
              onChange={(e) => setTime(e.target.value)}
            />
          </label>
          <button className="button primary" disabled={busy}>
            <Plus size={15} />
            Schedule
          </button>
        </form>
      ) : (
        <p className="muted">Connect Gmail to schedule emails.</p>
      )}
    </section>
  );
}

export function RunHistory({
  data,
  busy,
  act,
  navigate,
  openPattern,
  openApproval,
  replay,
  setDeleteApp,
}) {
  const pending = data.runs.filter((r) => r.status === "pending").length;
  return (
    <>
      <div className="section-heading">
        <h2>
          Activity log <span className="count-pill">{data.runs.length}</span>
        </h2>
        <span className="muted">{pending} awaiting review</span>
      </div>
      {data.runs.length === 0 ? (
        <Empty
          title="A clean slate"
          text="Approve a pattern, then replay a historical event to see a proposal here."
          icon={History}
          action={
            <button className="button" onClick={() => navigate("Automations")}>
              View automations
              <ArrowRight size={15} />
            </button>
          }
        />
      ) : (
        <div className="runs-list">
          {data.runs.map((run) => (
            <motion.article
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              className="run-card"
              key={run.id}
            >
              <div className="run-heading">
                <span className={`run-icon ${run.status}`}>
                  {run.status === "pending" ? (
                    <Clock3 size={20} />
                  ) : (
                    <CheckCheck size={20} />
                  )}
                </span>
                <div className="grow">
                  <h3>{run.recipe_name}</h3>
                  <p>
                    {date(run.created_at)} · Recipe v{run.version} ·{" "}
                    {run.kind === "schedule"
                      ? "Scheduled"
                      : run.mode === "live"
                        ? "Live activity"
                        : "Historical replay"}
                  </p>
                </div>
                <Status value={run.status} />
              </div>
              <div className="run-actions">
                {run.actions.map((a, i) => (
                  <span key={i}>
                    <AppIcon app={a.app} small />
                    {actionLabel(a)}
                  </span>
                ))}
              </div>
              <p className="run-result">{run.result}</p>
              <div className="run-footer">
                <code>{run.trigger_event_id}</code>
                <div>
                  {run.status === "pending" && (
                    <>
                      <button
                        className="button"
                        disabled={busy}
                        onClick={() =>
                          act(
                            () => request(`/runs/${run.id}/dismiss`, "POST"),
                            "Proposal dismissed.",
                          )
                        }
                      >
                        Dismiss
                      </button>
                      <button
                        className="button primary"
                        disabled={busy || data.paused}
                        onClick={() =>
                          act(
                            () => request(`/runs/${run.id}/confirm`, "POST"),
                            run.mode === "live"
                              ? "Action result saved."
                              : "Simulation completed. No real apps were changed.",
                          )
                        }
                      >
                        <Check size={15} />
                        {run.mode === "live"
                          ? "Confirm live actions"
                          : "Confirm simulation"}
                      </button>
                    </>
                  )}
                  {run.status === "completed" && run.kind !== "schedule" && (
                    <button
                      className="button"
                      disabled={busy}
                      onClick={() =>
                        act(
                          () => request(`/runs/${run.id}/undo`, "POST"),
                          "Undo result saved.",
                        )
                      }
                    >
                      <RotateCcw size={14} />
                      Undo reversible actions
                    </button>
                  )}
                </div>
              </div>
            </motion.article>
          ))}
        </div>
      )}
    </>
  );
}

export function Connections({
  data,
  busy,
  act,
  navigate,
  openPattern,
  openApproval,
  replay,
  setDeleteApp,
}) {
  return (
    <>
      <div className="connection-banner">
        <ShieldCheck size={24} />
        <div>
          <h3>
            {data.connections.some((c) => c.live)
              ? "Connected accounts"
              : "Using sample history"}
          </h3>
          <p>
            {data.connections.some((c) => c.live)
              ? "Manage the activity imported from your connected accounts."
              : "Current activity comes from sample history. No real accounts are connected."}
          </p>
        </div>
      </div>
      <div className="connections-grid">
        {data.connections.map((c) => (
          <motion.article
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            className="connection-card"
            key={c.id}
          >
            <div className="card-top">
              <AppIcon app={c.id} />
              <Status
                value={
                  c.live ? "live" : c.connected ? "connected" : "disconnected"
                }
              />
            </div>
            <h3>{c.name}</h3>
            <p>
              {c.id === "slack"
                ? "Channel names and message activity"
                : c.description}
            </p>
            <div className="connection-count">
              {c.event_count}
              <span>history events</span>
            </div>
            <div className="scope-note">
              <ShieldCheck size={14} />
              {c.live ? "Connected account" : "Sample history only"}
            </div>
            {!c.live && c.oauth_configured && (
              <a
                className="button primary full"
                href={`/api/oauth/${c.id}/start`}
                title={c.scopes}
              >
                <Plus size={16} />
                Connect {c.name}
              </a>
            )}
            {c.connected ? (
              <button
                className="button full"
                disabled={busy}
                onClick={() => setDeleteApp(c)}
              >
                <Unplug size={14} />
                Disconnect & delete data
              </button>
            ) : (
              <button
                className="button primary full"
                disabled={busy}
                onClick={() =>
                  act(
                    () => request(`/connections/${c.id}/demo`, "POST"),
                    `${c.name} history restored.`,
                  )
                }
              >
                <Plus size={16} />
                Restore history
              </button>
            )}
          </motion.article>
        ))}
      </div>
    </>
  );
}
