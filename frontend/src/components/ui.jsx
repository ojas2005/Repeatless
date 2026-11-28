import { useEffect, useRef } from "react";
import * as Dialog from "@radix-ui/react-dialog";
import { animate, motion, useReducedMotion } from "motion/react";
import { ArrowRight, Clock3, X } from "lucide-react";
import { appNames } from "../lib/format";

export function AppIcon({ app, small = false }) {
  return (
    <span
      className={`app-icon ${app} ${small ? "small" : ""}`}
      aria-label={appNames[app]}
    >
      {app === "gmail" ? (
        <svg viewBox="0 0 24 24" fill="none" aria-hidden="true">
          <path d="M3 6v13h4V9" stroke="#4285f4" strokeWidth="3" />
          <path d="M21 6v13h-4V9" stroke="#34a853" strokeWidth="3" />
          <path
            d="m3 6 9 7 9-7"
            stroke="#ea4335"
            strokeWidth="3"
            strokeLinejoin="round"
          />
        </svg>
      ) : app === "calendar" ? (
        <span className="calendar-mark">31</span>
      ) : app === "schedule" ? (
        <Clock3 size={small ? 13 : 18} strokeWidth={2.2} />
      ) : (
        <svg viewBox="0 0 24 24" aria-hidden="true">
          <path
            d="M9 3v8M3 9h8"
            stroke="#36c5f0"
            strokeWidth="4"
            strokeLinecap="round"
          />
          <path
            d="M15 3v8M15 9h6"
            stroke="#2eb67d"
            strokeWidth="4"
            strokeLinecap="round"
          />
          <path
            d="M21 15h-8M15 15v6"
            stroke="#ecb22e"
            strokeWidth="4"
            strokeLinecap="round"
          />
          <path
            d="M9 21v-8M9 15H3"
            stroke="#e01e5a"
            strokeWidth="4"
            strokeLinecap="round"
          />
        </svg>
      )}
    </span>
  );
}
export function AppFlow({ apps }) {
  return (
    <div className="app-flow">
      {apps.map((app, i) => (
        <span className="flow-part" key={app}>
          {i > 0 && <ArrowRight size={13} />}
          <AppIcon app={app} />
        </span>
      ))}
    </div>
  );
}
const sentence = (text) => text.charAt(0).toUpperCase() + text.slice(1);
export function Status({ value }) {
  return (
    <span className={`status ${value}`}>
      {value === "shadow"
        ? "Shadow mode"
        : value === "connected"
          ? "History available"
          : value === "disconnected"
            ? "No history"
            : sentence(value.replaceAll("_", " "))}
    </span>
  );
}
export function AnimatedNumber({ value }) {
  const ref = useRef(null),
    previous = useRef(0),
    reduce = useReducedMotion();
  useEffect(() => {
    const control = animate(previous.current, value, {
      duration: reduce ? 0 : 0.7,
      ease: [0.22, 1, 0.36, 1],
      onUpdate: (n) => {
        if (ref.current)
          ref.current.textContent = Math.round(n).toLocaleString();
      },
    });
    previous.current = value;
    return () => control.stop();
  }, [value, reduce]);
  return (
    <span ref={ref} aria-label={String(value)}>
      {value}
    </span>
  );
}
export function Modal({
  open,
  onClose,
  children,
  drawer = false,
  className = "",
  label,
  error,
}) {
  const opener = useRef(null),
    retained = useRef(children);
  if (open) retained.current = children;
  return (
    <Dialog.Root
      open={open}
      onOpenChange={(value) => {
        if (!value) onClose();
      }}
    >
      <Dialog.Portal>
        <Dialog.Overlay className="dialog-overlay" />
        <Dialog.Content
          className={`${drawer ? "drawer" : "modal"} ${className}`}
          aria-describedby={undefined}
          onOpenAutoFocus={() => {
            opener.current = document.activeElement;
          }}
          onCloseAutoFocus={(event) => {
            event.preventDefault();
            if (opener.current?.isConnected) opener.current.focus();
          }}
        >
          <Dialog.Title className="sr-only">{label}</Dialog.Title>
          {error && (
            <div className="dialog-error" role="alert">
              {error}
            </div>
          )}
          {open ? children : retained.current}
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
export function Empty({ title, text, icon: Icon, action }) {
  return (
    <motion.div
      className="empty"
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
    >
      <span>
        <Icon size={28} />
      </span>
      <h2>{title}</h2>
      <p>{text}</p>
      {action}
    </motion.div>
  );
}
export function ErrorBanner({ error, onClose }) {
  return (
    <div role="alert" className="error-banner">
      <span>{error}</span>
      <button
        className="icon-button"
        aria-label="Dismiss error"
        onClick={onClose}
      >
        <X size={16} />
      </button>
    </div>
  );
}
// Blur fade entrance, adapted from Magic UI's BlurFade (magicui.design, MIT).
export const blurFade = {
  initial: { opacity: 0, y: 8, filter: "blur(6px)" },
  animate: { opacity: 1, y: 0, filter: "blur(0px)" },
};
export function BlurFade({ children, delay = 0, className }) {
  const reduce = useReducedMotion();
  return (
    <motion.div
      className={className}
      initial={reduce ? false : blurFade.initial}
      animate={blurFade.animate}
      transition={{ duration: 0.45, delay, ease: [0.22, 1, 0.36, 1] }}
    >
      {children}
    </motion.div>
  );
}
