import { useEffect, useRef, useState } from "react";
import {
  AnimatePresence,
  motion,
  useInView,
  useReducedMotion,
} from "motion/react";
import {
  Check,
  ChevronRight,
  Pause,
  Play,
  RotateCcw,
  ShieldCheck,
} from "lucide-react";
import { AppIcon } from "./ui";

export default function WorkflowPreview({ pattern }) {
  const reduce = useReducedMotion();
  const ref = useRef(null);
  const visible = useInView(ref, { amount: 0.4 });
  const [playing, setPlaying] = useState(false);
  const [step, setStep] = useState(-1);
  const autoStarted = useRef(false);
  const nodes = [
    {
      app: pattern.recipe.trigger.app,
      title:
        pattern.recipe.trigger.app === "gmail"
          ? "An email arrives"
          : "A meeting ends",
      detail:
        pattern.recipe.trigger.filter.from_domain ||
        pattern.recipe.trigger.filter.title,
    },
    ...pattern.recipe.actions.map((a) => ({
      app: a.app,
      title: a.op.replaceAll("_", " "),
      detail: a.label || a.to || a.channel || a.title || "Clear the inbox",
    })),
  ];
  const complete = step >= nodes.length;

  useEffect(() => {
    if (visible && !reduce && !autoStarted.current) {
      autoStarted.current = true;
      setStep(0);
      setPlaying(true);
    }
  }, [visible, reduce]);
  useEffect(() => {
    if (!playing || !visible) return;
    if (complete) {
      setPlaying(false);
      return;
    }
    const timer = setTimeout(
      () => setStep((value) => value + 1),
      reduce ? 300 : 1500,
    );
    return () => clearTimeout(timer);
  }, [playing, visible, step, complete, reduce]);

  function toggle() {
    autoStarted.current = true;
    if (playing) {
      setPlaying(false);
      return;
    }
    if (step < 0 || complete) setStep(0);
    setPlaying(true);
  }
  return (
    <div
      ref={ref}
      className={`feature-visual interactive-flow ${playing ? "is-playing" : ""}`}
    >
      <div className="visual-grid" />
      <div className="flow-aura" aria-hidden="true" />
      <div className="preview-toolbar">
        <div className="visual-caption">
          <span />
          WORKFLOW PREVIEW
        </div>
        <button
          className="preview-play"
          onClick={toggle}
          aria-label={
            playing
              ? "Pause workflow preview"
              : complete
                ? "Replay workflow preview"
                : "Play workflow preview"
          }
        >
          {playing ? (
            <Pause size={13} />
          ) : complete ? (
            <RotateCcw size={13} />
          ) : (
            <Play size={13} />
          )}
          <span>{playing ? "Pause" : complete ? "Replay" : "Play"}</span>
        </button>
      </div>
      <div className="workflow-preview">
        {nodes.map((node, i) => (
          <div className="flow-step" key={i}>
            {i > 0 && (
              <span
                className={`connector-line ${step >= i ? "connected" : ""}`}
              >
                <motion.span
                  initial={false}
                  animate={{ scaleY: step >= i ? 1 : 0 }}
                  transition={{ duration: reduce ? 0 : 0.45 }}
                />
              </span>
            )}
            <motion.button
              className={`flow-node ${step === i ? "current" : ""} ${step > i ? "finished" : ""}`}
              onClick={() => {
                autoStarted.current = true;
                setPlaying(false);
                setStep(i);
              }}
              aria-label={`Preview step ${i + 1}: ${node.title}`}
              aria-pressed={step === i}
              initial={reduce ? false : { opacity: 0, x: 18 }}
              animate={{ opacity: 1, x: step === i && !reduce ? -6 : 0 }}
              transition={{ type: "spring", stiffness: 260, damping: 25 }}
            >
              <AppIcon app={node.app} />
              <div>
                <small>
                  {i === 0 ? "TRIGGER" : `STEP ${String(i).padStart(2, "0")}`}
                </small>
                <strong>{node.title}</strong>
                <span>{node.detail}</span>
              </div>
              <span
                className={`node-check ${step === i && playing ? "processing" : ""}`}
              >
                <AnimatePresence mode="wait" initial={false}>
                  <motion.span
                    key={step > i ? "done" : "waiting"}
                    initial={{ opacity: 0, scale: 0.6 }}
                    animate={{ opacity: 1, scale: 1 }}
                    exit={{ opacity: 0, scale: 0.6 }}
                  >
                    {step > i ? (
                      <Check size={13} />
                    ) : step === i ? (
                      <span className="processing-dot" />
                    ) : (
                      <ChevronRight size={13} />
                    )}
                  </motion.span>
                </AnimatePresence>
              </span>
            </motion.button>
          </div>
        ))}
      </div>
      <div className="preview-progress" aria-hidden="true">
        {nodes.map((_, i) => (
          <span key={i}>
            <motion.i
              initial={false}
              animate={{ scaleX: step > i ? 1 : step === i ? 0.5 : 0 }}
              transition={{ duration: reduce ? 0 : 0.45 }}
            />
          </span>
        ))}
      </div>
      <div className="preview-status" aria-live="polite">
        <AnimatePresence mode="wait">
          <motion.span
            key={`${step}-${playing}`}
            initial={{ opacity: 0, y: 4 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -4 }}
            transition={{ duration: 0.15 }}
          >
            {complete
              ? "Flow complete. No actions were sent."
              : step >= 0
                ? `${playing ? "Previewing" : "Inspecting"} ${nodes[step].title.toLowerCase()}`
                : "Press play to follow the workflow."}
          </motion.span>
        </AnimatePresence>
      </div>
      <div className="proof-chip">
        <ShieldCheck size={15} />
        <strong>
          {pattern.backtest.matched}/{pattern.backtest.would_fire}
        </strong>{" "}
        historical matches
      </div>
    </div>
  );
}
