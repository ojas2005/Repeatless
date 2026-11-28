import * as Tabs from "@radix-ui/react-tabs";
import { motion } from "motion/react";
import {
  AlertTriangle,
  ArrowRight,
  Check,
  Clock3,
  Play,
  RotateCcw,
  ShieldCheck,
  SlidersHorizontal,
  X,
} from "lucide-react";
import { AppFlow, AppIcon, Modal, Status } from "./ui";
import {
  actionLabel,
  appNames,
  date,
  describePattern,
  minutes,
  request,
  triggerText,
} from "../lib/format";
export default function PatternDetail({
  pattern,
  onClose,
  detailTab,
  setDetailTab,
  excluded,
  setExcluded,
  busy,
  paused,
  act,
  feedback,
  openApproval,
  replay,
  error,
}) {
  return (
    <Modal
      error={error}
      open={!!pattern}
      onClose={onClose}
      drawer
      label="Pattern details"
    >
      {pattern && (
        <>
          <div className="drawer-header">
            <span className="drawer-label">Pattern</span>
            <button
              className="icon-button"
              aria-label="Close pattern details"
              onClick={onClose}
            >
              <X size={20} />
            </button>
          </div>
          <div className="drawer-title">
            <AppFlow apps={pattern.apps} />
            <h2>{pattern.name}</h2>
            <p>{describePattern(pattern)}</p>
            <div className="detail-meta">
              <Status value={pattern.status} />
              <span>Version {pattern.version}</span>
              {pattern.schedule_timezone && (
                <span>Timezone: {pattern.schedule_timezone}</span>
              )}
              <span>
                {pattern.source === "assistant"
                  ? "Created from chat"
                  : `${pattern.support_count} observed repetitions`}
              </span>
            </div>
          </div>
          <Tabs.Root
            className="detail-root"
            value={detailTab}
            onValueChange={setDetailTab}
          >
            <Tabs.List className="detail-tabs" aria-label="Pattern information">
              {["Overview", "Evidence", "Recipe"].map((tab) => (
                <Tabs.Trigger value={tab} key={tab}>
                  {detailTab === tab && (
                    <motion.span
                      className="tab-indicator"
                      layoutId="pattern-tab"
                      transition={{
                        type: "spring",
                        stiffness: 400,
                        damping: 32,
                      }}
                    />
                  )}
                  <span>{tab}</span>
                </Tabs.Trigger>
              ))}
            </Tabs.List>
            <div className="drawer-body">
              <Tabs.Content value="Overview" className="tab-panel">
                <div className="detail-section-title">
                  <h3>Tested against your history</h3>
                  <span className="subtle-tag">30-day backtest</span>
                </div>
                <div className="backtest-grid">
                  {[
                    ["Would fire", pattern.backtest.would_fire],
                    ["Matched", pattern.backtest.matched],
                    ["Wrong fires", pattern.backtest.wrong_fires],
                    ["Missed", pattern.backtest.misses],
                  ].map(([label, value]) => (
                    <div
                      key={label}
                      className={
                        label === "Wrong fires" && value > 0
                          ? "warning-metric"
                          : ""
                      }
                    >
                      <strong>{value}</strong>
                      <span>{label}</span>
                    </div>
                  ))}
                </div>
                <div className="match-track">
                  {pattern.backtest.fired_event_ids.map((id) => (
                    <span
                      key={id}
                      title={
                        pattern.backtest.wrong_fire_event_ids.includes(id)
                          ? "Wrong fire"
                          : "Historical match"
                      }
                      className={
                        pattern.backtest.wrong_fire_event_ids.includes(id)
                          ? "wrong"
                          : ""
                      }
                    />
                  ))}
                </div>
                <div className="track-label">
                  <span>
                    <i />
                    Historical match
                  </span>
                  <span>
                    <i className="wrong" />
                    Wrong fire
                  </span>
                </div>
                <div className="savings-box">
                  <Clock3 size={21} />
                  <div>
                    <strong>
                      {minutes(pattern.backtest.minutes_saved)} of potential
                      time back
                    </strong>
                    <span>Estimated from matched actions in this history.</span>
                  </div>
                </div>
                {pattern.backtest.wrong_fires > 0 && (
                  <div className="warning-box">
                    <AlertTriangle size={18} />
                    <div>
                      <strong>
                        {pattern.backtest.wrong_fires} trigger needs a closer
                        look
                      </strong>
                      <p>
                        The recipe would act where no matching action was found.
                        Review the evidence or exclude a sender before
                        approving.
                      </p>
                      <button onClick={() => setDetailTab("Evidence")}>
                        Inspect wrong fires
                        <ArrowRight size={14} />
                      </button>
                    </div>
                  </div>
                )}
                <h3 className="spaced">What this recipe does</h3>
                <div className="recipe-steps">
                  <div>
                    <span className="step-number">01</span>
                    <div>
                      <small>Trigger</small>
                      <strong>{triggerText(pattern.recipe.trigger)}</strong>
                      <p>
                        {Object.values(pattern.recipe.trigger.filter).join(
                          " · ",
                        )}
                      </p>
                    </div>
                  </div>
                  {pattern.recipe.actions.map((a, i) => (
                    <div key={i}>
                      <span className="step-number">
                        {String(i + 2).padStart(2, "0")}
                      </span>
                      <div>
                        <small>{appNames[a.app]}</small>
                        <strong>{actionLabel(a)}</strong>
                      </div>
                    </div>
                  ))}
                </div>
                <div className="refine-box">
                  <div>
                    <SlidersHorizontal size={17} />
                    <h3>Make it fit your workflow</h3>
                  </div>
                  <label htmlFor="excluded-senders">Skip these senders</label>
                  <input
                    id="excluded-senders"
                    value={excluded}
                    onChange={(e) => setExcluded(e.target.value)}
                    placeholder="Enter an email address"
                    disabled={pattern.recipe.trigger.app !== "gmail"}
                  />
                  <p>
                    Separate email addresses with commas. Saving reruns the
                    backtest and resets approval.
                  </p>
                  <button
                    className="button"
                    disabled={busy || pattern.recipe.trigger.app !== "gmail"}
                    onClick={() =>
                      act(
                        () =>
                          request(`/patterns/${pattern.id}/recipe`, "PATCH", {
                            version: pattern.version,
                            excluded_senders: excluded
                              .split(",")
                              .map((s) => s.trim())
                              .filter(Boolean),
                          }),
                        "Recipe updated and backtested.",
                      )
                    }
                  >
                    <RotateCcw size={14} />
                    Save & backtest
                  </button>
                </div>
              </Tabs.Content>
              <Tabs.Content value="Evidence" className="tab-panel">
                <h3>The activity behind this pattern</h3>
                {pattern.source === "assistant" && (
                  <p className="muted">
                    Created from chat, with no mined evidence. The backtest
                    compares this recipe with stored history; zero misses does
                    not establish completeness.
                  </p>
                )}
                <p className="muted">
                  {pattern.live
                    ? "Activity from your connected apps."
                    : "Sample activity · Oct 28–Nov 26, 2026."}
                </p>
                {pattern.wrong_fire_events.map((e) => (
                  <div className="evidence-warning" key={e.id}>
                    <span>
                      <AlertTriangle size={16} />
                      Wrong fire
                    </span>
                    <strong>{e.features.subject || e.features.title}</strong>
                    <p>
                      {e.features.from_email} · {date(e.occurred_at)}
                    </p>
                    <small>
                      No matching historical action followed this trigger.
                    </small>
                  </div>
                ))}
                {pattern.evidence.map((chain, index) => (
                  <div className="evidence-chain" key={chain[0].id}>
                    <div className="evidence-top">
                      <span>Occurrence {index + 1}</span>
                      <span>{date(chain[0].occurred_at)}</span>
                    </div>
                    {chain.map((e) => (
                      <div className="evidence-event" key={e.id}>
                        <AppIcon app={e.app} small />
                        <div>
                          <strong>
                            {e.features.subject ||
                              (e.verb === "event.ended"
                                ? e.features.title
                                : actionLabel({
                                    app: e.app,
                                    op: e.verb,
                                    ...e.features,
                                  }))}
                          </strong>
                          <span>
                            {e.features.from_email ||
                              e.features.source_key ||
                              e.object_key}
                          </span>
                        </div>
                        <Check size={14} />
                      </div>
                    ))}
                  </div>
                ))}
              </Tabs.Content>
              <Tabs.Content value="Recipe" className="tab-panel">
                <div className="detail-section-title">
                  <h3>Validated recipe</h3>
                  <span className="subtle-tag">Version {pattern.version}</span>
                </div>
                <p className="muted">
                  The trigger, rules, and actions behind this automation.
                </p>
                <pre>{JSON.stringify(pattern.recipe, null, 2)}</pre>
                <div className="info-strip">
                  <ShieldCheck size={18} />
                  Historical replays are simulated. Any live proposal is
                  labelled before confirmation.
                </div>
              </Tabs.Content>
            </div>
          </Tabs.Root>
          <div className="drawer-footer">
            {feedback && (
              <p className="dialog-feedback" role="status">
                {feedback}
              </p>
            )}
            <div>
              <ShieldCheck size={17} />
              <span>
                {pattern.status === "shadow"
                  ? "Every replay needs your confirmation."
                  : "Start in shadow mode. Stay in control."}
              </span>
            </div>
            {pattern.status === "shadow" ? (
              <button
                className="button primary full"
                disabled={busy || paused}
                onClick={() => replay(pattern)}
              >
                <Play size={16} />
                Replay a historical event
              </button>
            ) : (
              <button
                className="button primary full"
                disabled={busy || paused}
                onClick={() => openApproval(pattern)}
              >
                Review & approve <ArrowRight size={16} />
              </button>
            )}
          </div>
        </>
      )}
    </Modal>
  );
}
