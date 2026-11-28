import { useCallback, useEffect, useRef, useState } from "react";
import {
  AnimatePresence,
  motion,
  MotionConfig,
  useReducedMotion,
} from "motion/react";
import { Toaster, toast as notify } from "sonner";
import {
  ArrowRight,
  Check,
  LoaderCircle,
  ShieldCheck,
  Unplug,
  X,
} from "lucide-react";
import { Sidebar, Topbar, PageTitle } from "./components/Layout";
import { useTheme } from "./lib/theme";
import Discovery from "./components/Discovery";
import AssistantPanel from "./components/AssistantPanel";
import PatternDetail from "./components/PatternDetail";
import {
  Automations,
  Connections,
  RunHistory,
} from "./components/WorkspacePages";
import { ErrorBanner, Modal } from "./components/ui";
import { actionLabel, request } from "./lib/format";

export default function App() {
  const [data, setData] = useState(null),
    [view, setView] = useState(() => {
      const value = new URLSearchParams(window.location.search).get("view");
      return ["Discover", "Automations", "Run history", "Connections"].includes(
        value,
      )
        ? value
        : "Discover";
    });
  const [search, setSearch] = useState(""),
    [filter, setFilter] = useState("all");
  const [selected, setSelected] = useState(null),
    [detailTab, setDetailTab] = useState("Overview"),
    [excluded, setExcluded] = useState("");
  const [busy, setBusy] = useState(false),
    [error, setError] = useState(""),
    [feedback, setFeedback] = useState("");
  const [approval, setApproval] = useState(null),
    [ack, setAck] = useState(false),
    [deleteApp, setDeleteApp] = useState(null),
    [help, setHelp] = useState(false);
  const [assistantOpen, setAssistantOpen] = useState(false);
  const reduce = useReducedMotion();
  const { theme, setTheme, resolvedTheme } = useTheme();
  const [collapsed, setCollapsed] = useState(false);
  const revision = useRef(0);
  const [refreshing, setRefreshing] = useState(false);
  const [updatedAt, setUpdatedAt] = useState(null);
  const refresh = useCallback(async () => {
    const current = ++revision.current;
    const next = await request("/workspace");
    if (current === revision.current) {
      setData(next);
      setUpdatedAt(new Date());
    }
    return next;
  }, []);
  useEffect(() => {
    refresh().catch((e) => setError(e.message));
  }, [refresh]);
  useEffect(() => {
    if (busy) return;
    const timer = setInterval(() => {
      if (!document.hidden) refresh().catch(() => {});
    }, 30000);
    return () => clearInterval(timer);
  }, [busy, refresh]);
  async function manualRefresh() {
    setRefreshing(true);
    setError("");
    try {
      await refresh();
      notify.success("Workspace refreshed.");
    } catch (e) {
      setError(e.message);
    } finally {
      setRefreshing(false);
    }
  }
  useEffect(() => {
    window.scrollTo({ top: 0, behavior: "instant" });
  }, [view]);
  useEffect(() => {
    if (!feedback) return;
    const timer = setTimeout(() => setFeedback(""), 4500);
    return () => clearTimeout(timer);
  }, [feedback]);
  const pattern = data?.patterns.find((p) => p.id === selected);

  async function act(fn, message) {
    revision.current += 1;
    setBusy(true);
    setError("");
    try {
      await fn();
      await refresh();
      if (message) {
        setFeedback(message);
        notify.success(message);
      }
      return true;
    } catch (e) {
      setError(e.message);
      return false;
    } finally {
      setBusy(false);
    }
  }
  function navigate(page) {
    setView(page);
    setSearch("");
    setFilter("all");
    setError("");
  }
  function openPattern(p) {
    setSelected(p.id);
    setDetailTab("Overview");
    setError("");
    setFeedback("");
    setExcluded(
      p.recipe.conditions
        .flatMap((c) => (c.field === "from_email" ? c.value : []))
        .join(", "),
    );
  }
  function openApproval(p) {
    setApproval(p);
    setAck(false);
    setError("");
  }
  async function replay(p) {
    const used = new Set(
      data.runs
        .filter((r) => r.recipe_id === p.id && r.version === p.version)
        .map((r) => r.trigger_event_id),
    );
    const eventId = p.backtest.fired_event_ids.find((id) => !used.has(id));
    if (!eventId) {
      notify.info("All matching events have been replayed for this version.");
      return;
    }
    if (
      await act(
        () =>
          request(`/patterns/${p.id}/simulate`, "POST", {
            version: p.version,
            event_id: eventId,
          }),
        "Proposal added to your run history.",
      )
    ) {
      setSelected(null);
      setView("Run history");
    }
  }
  const pageProps = {
    data,
    busy,
    act,
    navigate,
    openPattern,
    openApproval,
    replay,
    setDeleteApp,
  };
  return (
    <MotionConfig
      reducedMotion="user"
      transition={{ duration: 0.28, ease: [0.22, 1, 0.36, 1] }}
    >
      <div className={`app-shell ${collapsed ? "sidebar-collapsed" : ""}`}>
        <a className="skip-link" href="#main-content">
          Skip to content
        </a>
        <Sidebar
          theme={theme}
          setTheme={setTheme}
          collapsed={collapsed}
          view={view}
          navigate={navigate}
          data={data}
          onHelp={() => setHelp(true)}
        />
        <div className="main-shell">
          <Topbar
            resolvedTheme={resolvedTheme}
            setTheme={setTheme}
            collapsed={collapsed}
            setCollapsed={setCollapsed}
            navigate={navigate}
            view={view}
            data={data}
            busy={busy}
            refreshing={refreshing}
            onRefresh={manualRefresh}
            updatedAt={updatedAt}
          />
          {error && !pattern && !approval && !deleteApp && (
            <ErrorBanner error={error} onClose={() => setError("")} />
          )}
          {!data ? (
            <div className="loading">
              <LoaderCircle className="spin" />
              <h2>Connecting the dots…</h2>
              <p>Loading your activity and patterns.</p>
              {error && (
                <button className="button primary" onClick={() => act(refresh)}>
                  Try again
                </button>
              )}
            </div>
          ) : (
            <AnimatePresence mode="wait" initial={false}>
              <motion.main
                id="main-content"
                key={view}
                initial={{ opacity: 0, y: reduce ? 0 : 12 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: reduce ? 0 : -6 }}
                transition={{ duration: reduce ? 0 : 0.22 }}
              >
                <PageTitle
                  view={view}
                  onCreate={() => setAssistantOpen(true)}
                  paused={data.paused}
                  busy={busy}
                  togglePause={() =>
                    act(
                      () =>
                        request("/workspace", "PATCH", {
                          paused: !data.paused,
                        }),
                      data.paused
                        ? "Automations resumed."
                        : "All automations paused.",
                    )
                  }
                />
                {view === "Discover" && (
                  <Discovery
                    data={data}
                    search={search}
                    setSearch={setSearch}
                    filter={filter}
                    setFilter={setFilter}
                    openPattern={openPattern}
                  />
                )}
                {view === "Automations" && <Automations {...pageProps} />}
                {view === "Run history" && <RunHistory {...pageProps} />}
                {view === "Connections" && <Connections {...pageProps} />}
              </motion.main>
            </AnimatePresence>
          )}
        </div>
        <AssistantPanel
          open={assistantOpen}
          onClose={() => setAssistantOpen(false)}
          available={!!data?.gpt?.available}
          onConnections={() => {
            setAssistantOpen(false);
            navigate("Connections");
          }}
          onSaved={async (pattern) => {
            await refresh();
            setAssistantOpen(false);
            openPattern(pattern);
          }}
        />
        <PatternDetail
          pattern={pattern}
          onClose={() => {
            setSelected(null);
            setError("");
          }}
          detailTab={detailTab}
          setDetailTab={setDetailTab}
          excluded={excluded}
          setExcluded={setExcluded}
          busy={busy}
          paused={data?.paused}
          act={act}
          feedback={feedback}
          openApproval={openApproval}
          replay={replay}
          error={error}
        />
        <Modal
          error={error}
          open={!!approval}
          onClose={() => setApproval(null)}
          label="Approve shadow mode"
        >
          {approval && (
            <div className="modal-content">
              <div className="modal-icon">
                <ShieldCheck size={26} />
              </div>
              <h2>Approve in shadow mode</h2>
              <p>
                Approve <strong>{approval.name}</strong> in shadow mode. You’ll
                review and confirm every proposed action.
              </p>
              <div className="approval-summary">
                {approval.recipe.actions.map((a, i) => (
                  <div key={i}>
                    <Check size={16} />
                    {actionLabel(a)}
                  </div>
                ))}
              </div>
              <div className="info-strip">
                {approval.live
                  ? "Historical replays are simulated. New activity can create live proposals that require a separate confirmation."
                  : "Actions will be simulated. No emails, calendar events, or messages will be sent to real accounts."}
              </div>
              {approval.backtest.wrong_fires > 0 && (
                <label className="checkbox-label">
                  <input
                    type="checkbox"
                    checked={ack}
                    onChange={(e) => setAck(e.target.checked)}
                  />
                  <span>
                    I reviewed the {approval.backtest.wrong_fires} wrong{" "}
                    {approval.backtest.wrong_fires === 1 ? "fire" : "fires"} in
                    the backtest and want to test this recipe with manual
                    confirmation.
                  </span>
                </label>
              )}
              <div className="modal-actions">
                <button className="button" onClick={() => setApproval(null)}>
                  Keep reviewing
                </button>
                <button
                  className="button primary"
                  disabled={busy || (approval.backtest.wrong_fires > 0 && !ack)}
                  onClick={async () => {
                    if (
                      await act(
                        () =>
                          request(`/patterns/${approval.id}/approve`, "POST", {
                            version: approval.version,
                            acknowledge_wrong_fires: ack,
                          }),
                        "Approved for shadow mode.",
                      )
                    )
                      setApproval(null);
                  }}
                >
                  Approve shadow mode
                  <Check size={16} />
                </button>
              </div>
            </div>
          )}
        </Modal>
        <Modal
          error={error}
          open={!!deleteApp}
          onClose={() => setDeleteApp(null)}
          label="Disconnect app"
        >
          {deleteApp && (
            <div className="modal-content">
              <div className="modal-icon">
                <Unplug size={26} />
              </div>
              <h2>Disconnect {deleteApp.name}?</h2>
              <p>
                Its history, dependent recipes, and run records will be deleted.
                The sample history can be restored at any time.
              </p>
              <div className="modal-actions">
                <button className="button" onClick={() => setDeleteApp(null)}>
                  Cancel
                </button>
                <button
                  className="button danger"
                  disabled={busy}
                  onClick={async () => {
                    if (
                      await act(
                        () => request(`/connections/${deleteApp.id}`, "DELETE"),
                        "App history deleted.",
                      )
                    )
                      setDeleteApp(null);
                  }}
                >
                  Disconnect & delete
                </button>
              </div>
            </div>
          )}
        </Modal>
        <Modal
          open={help}
          onClose={() => setHelp(false)}
          label="How Repeatless works"
        >
          <div className="modal-content">
            <button
              className="modal-close icon-button"
              aria-label="Close help"
              onClick={() => setHelp(false)}
            >
              <X size={20} />
            </button>
            <div className="modal-icon">
              <ShieldCheck size={26} />
            </div>
            <h2>From repetition to a recipe.</h2>
            <p>Start with a pattern. Finish with more time.</p>
            <ol className="help-steps">
              <li>
                <strong>Discover</strong>
                <span>Find repeated activity across your tools.</span>
              </li>
              <li>
                <strong>Review</strong>
                <span>
                  Inspect the evidence and see how a recipe performs against the
                  history.
                </span>
              </li>
              <li>
                <strong>Refine</strong>
                <span>Exclude senders and run the backtest again.</span>
              </li>
              <li>
                <strong>Approve</strong>
                <span>
                  Start in shadow mode and confirm each simulated action.
                </span>
              </li>
            </ol>
            <button
              className="button primary full"
              onClick={() => {
                setHelp(false);
                navigate("Discover");
              }}
            >
              Explore your patterns
              <ArrowRight size={16} />
            </button>
          </div>
        </Modal>
        <Toaster
          theme={resolvedTheme}
          position="bottom-right"
          closeButton
          richColors
          toastOptions={{ className: "app-toast" }}
        />
        <AnimatePresence>
          {busy && (
            <motion.div
              className="busy-indicator"
              aria-label="Saving"
              initial={{ opacity: 0, scale: 0.8 }}
              animate={{ opacity: 1, scale: 1 }}
              exit={{ opacity: 0 }}
            >
              <LoaderCircle size={18} className="spin" />
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    </MotionConfig>
  );
}
