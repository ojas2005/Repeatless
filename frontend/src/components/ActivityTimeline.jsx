import { useMemo, useState } from "react";
import { AnimatePresence, motion, useReducedMotion } from "motion/react";
import { ArrowUpRight, BarChart3, X } from "lucide-react";

const shortDate = (value) =>
  new Date(value).toLocaleDateString(undefined, {
    month: "short",
    day: "numeric",
    timeZone: "UTC",
  });
export default function ActivityTimeline({ patterns, openPattern }) {
  const reduce = useReducedMotion();
  const [selected, setSelected] = useState(null);
  const [hovered, setHovered] = useState(null);
  const days = useMemo(() => {
    const triggers = new Map();
    for (const pattern of patterns)
      for (const chain of pattern.evidence) {
        const event = chain[0];
        if (!triggers.has(event.id))
          triggers.set(event.id, {
            date: event.occurred_at.slice(0, 10),
            patterns: new Map(),
          });
        triggers.get(event.id).patterns.set(pattern.id, pattern);
      }
    const dates = [...triggers.values()].map((e) => e.date).sort();
    if (!dates.length) return [];
    const first = Math.max(
      new Date(dates[0] + "T00:00:00Z").getTime(),
      new Date(dates.at(-1) + "T00:00:00Z").getTime() - 29 * 86400000,
    );
    return Array.from({ length: 30 }, (_, index) => {
      const day = new Date(first + index * 86400000).toISOString().slice(0, 10);
      const events = [...triggers.values()].filter((e) => e.date === day);
      const routines = new Map(
        events.flatMap((e) => [...e.patterns.entries()]),
      );
      return {
        date: day,
        count: events.length,
        patterns: [...routines.values()],
      };
    });
  }, [patterns]);
  if (!days.length) return null;
  const total = days.reduce((sum, d) => sum + d.count, 0);
  const peak = Math.max(...days.map((d) => d.count), 1);
  const active = hovered ?? selected;
  const day = active === null ? null : days[active];
  return (
    <section
      className="activity-timeline"
      aria-label="Routine activity over time"
    >
      <div className="timeline-heading">
        <div>
          <span className="timeline-icon">
            <BarChart3 size={18} />
          </span>
          <div>
            <h2>The rhythm behind your work</h2>
            <p>Select a day to explore its repeated routines.</p>
          </div>
        </div>
        <div className="timeline-value">
          <AnimatePresence mode="wait">
            <motion.strong
              key={day ? day.date : "all"}
              initial={{ opacity: 0, y: 6 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -6 }}
              transition={{ duration: 0.15 }}
            >
              {day ? day.count : total}
            </motion.strong>
          </AnimatePresence>
          <span>
            {day
              ? `repetitions · ${shortDate(day.date)}`
              : "observed repetitions"}
          </span>
        </div>
      </div>
      <div className="timeline-chart" onMouseLeave={() => setHovered(null)}>
        {days.map((item, index) => (
          <button
            className={`timeline-day ${active === index ? "active" : ""} ${item.count ? "has-activity" : ""}`}
            key={item.date}
            aria-label={`${shortDate(item.date)}: ${item.count} repetitions`}
            aria-pressed={selected === index}
            onMouseEnter={() => setHovered(index)}
            onFocus={() => setHovered(index)}
            onBlur={() => setHovered(null)}
            onClick={() => setSelected(selected === index ? null : index)}
          >
            <motion.span
              className="timeline-bar"
              initial={reduce ? false : { scaleY: 0 }}
              whileInView={{ scaleY: 1 }}
              viewport={{ once: true }}
              transition={{
                duration: 0.5,
                delay: reduce ? 0 : index * 0.012,
                ease: [0.22, 1, 0.36, 1],
              }}
              style={{ height: `${Math.max((item.count / peak) * 100, 4)}%` }}
            />
            {active === index && (
              <motion.span
                layoutId="timeline-tooltip"
                className={`timeline-tooltip ${index < 4 ? "edge-start" : index > 25 ? "edge-end" : ""}`}
                transition={{ duration: 0.1 }}
              >
                {shortDate(item.date)}
                <b>{item.count} repetitions</b>
              </motion.span>
            )}
          </button>
        ))}
      </div>
      <div className="timeline-axis">
        <span>{shortDate(days[0].date)}</span>
        <span>Matched routine activity</span>
        <span>{shortDate(days[29].date)}</span>
      </div>
      <AnimatePresence initial={false}>
        {selected !== null && (
          <motion.div
            className="timeline-detail"
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: "auto", opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={{ duration: reduce ? 0 : 0.24 }}
          >
            <div className="timeline-detail-inner">
              <div className="timeline-detail-heading">
                <strong>
                  {shortDate(days[selected].date)} · {days[selected].count}{" "}
                  repetitions
                </strong>
                <button
                  className="icon-button"
                  aria-label="Close activity day"
                  onClick={() => {
                    setSelected(null);
                    setHovered(null);
                  }}
                >
                  <X size={15} />
                </button>
              </div>
              <div className="day-patterns">
                {days[selected].patterns.length ? (
                  days[selected].patterns.map((p) => (
                    <button key={p.id} onClick={() => openPattern(p)}>
                      {p.name}
                      <ArrowUpRight size={14} />
                    </button>
                  ))
                ) : (
                  <p>No matching routines were observed on this day.</p>
                )}
              </div>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </section>
  );
}
