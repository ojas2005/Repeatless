import { useState } from "react";
import WorkflowPreview from "./WorkflowPreview";
import ActivityTimeline from "./ActivityTimeline";
import { AnimatePresence, motion, useReducedMotion } from "motion/react";
import {
  ArrowRight,
  ArrowUpRight,
  ArrowLeft,
  Clock3,
  History,
  Search,
  ShieldCheck,
  SlidersHorizontal,
} from "lucide-react";
import {
  AnimatedNumber,
  AppFlow,
  BlurFade,
  blurFade,
  Empty,
  Status,
} from "./ui";
import { appNames, describePattern, matchRate, minutes } from "../lib/format";

function ActivityBars({ pattern }) {
  const stamps = pattern.evidence.map((chain) =>
    new Date(chain[0].occurred_at).getTime(),
  );
  const start = stamps.length ? Math.min(...stamps) : 0;
  const bins = Array.from(
    { length: 30 },
    (_, index) =>
      stamps.filter((t) => Math.floor((t - start) / 86400000) === index).length,
  );
  const max = Math.max(...bins, 1);
  return (
    <div
      className="activity-bars"
      role="img"
      aria-label={`${pattern.support_count} observed repetitions over the history window`}
    >
      {bins.map((value, index) => (
        <motion.span
          key={index}
          initial={{ scaleY: 0 }}
          whileInView={{ scaleY: 1 }}
          viewport={{ once: true }}
          transition={{ duration: 0.4, delay: index * 0.01 }}
          className={value ? "filled" : ""}
          style={{ height: `${value ? 30 + (value / max) * 70 : 12}%` }}
        />
      ))}
    </div>
  );
}
export default function Discovery({
  data,
  search,
  setSearch,
  filter,
  setFilter,
  openPattern,
}) {
  const reduce = useReducedMotion();
  const patterns = data.patterns.filter(
    (p) =>
      (filter === "all" || p.apps.includes(filter)) &&
      `${p.name} ${describePattern(p)}`
        .toLowerCase()
        .includes(search.toLowerCase()),
  );
  const [featuredId, setFeaturedId] = useState(null);
  const [hovered, setHovered] = useState(null);
  const featured =
    patterns.find((p) => p.id === featuredId) ||
    patterns.find((p) => p.recipe.actions.some((a) => a.op === "forward")) ||
    patterns[0];
  const featuredIndex = patterns.findIndex((p) => p.id === featured?.id);
  function browse(direction) {
    setFeaturedId(
      patterns[(featuredIndex + direction + patterns.length) % patterns.length]
        .id,
    );
  }
  return (
    <>
      <BlurFade className="stat-strip" delay={0.05}>
        <div>
          <span>Patterns found</span>
          <strong>
            <AnimatedNumber value={data.patterns.length} />
          </strong>
        </div>
        <div>
          <span>Potential time back</span>
          <strong>{minutes(data.estimated_minutes)}</strong>
        </div>
        <div>
          <span>Events analyzed</span>
          <strong>
            <AnimatedNumber value={data.event_count} />
          </strong>
          <small>
            across {data.connections.filter((c) => c.connected).length} apps
          </small>
        </div>
      </BlurFade>
      <div className="section-heading">
        <div className="section-heading-left">
          <h2>Patterns</h2>
          <span className="count-pill">{patterns.length}</span>
        </div>
        <div className="filters">
          <label className="search">
            <Search size={17} />
            <input
              aria-label="Search patterns"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search patterns"
            />
          </label>
          <label className="select-filter">
            <SlidersHorizontal size={15} />
            <select
              aria-label="Filter by app"
              value={filter}
              onChange={(e) => setFilter(e.target.value)}
            >
              <option value="all">All apps</option>
              {Object.entries(appNames).map(([id, name]) => (
                <option key={id} value={id}>
                  {name}
                </option>
              ))}
            </select>
          </label>
        </div>
      </div>
      {featured ? (
        <>
          <motion.article
            className="featured-card"
            key={featured.id}
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            transition={{ duration: 0.3 }}
          >
            <div className="feature-content">
              <div className="feature-kicker">
                Featured
                {patterns.length > 1 && (
                  <div className="feature-navigation">
                    <span>
                      {featuredIndex + 1} / {patterns.length}
                    </span>
                    <button
                      aria-label="Previous workflow"
                      onClick={() => browse(-1)}
                    >
                      <ArrowLeft size={15} />
                    </button>
                    <button
                      aria-label="Next workflow"
                      onClick={() => browse(1)}
                    >
                      <ArrowRight size={15} />
                    </button>
                  </div>
                )}
              </div>
              <AppFlow apps={featured.apps} />
              <h2>{featured.name}</h2>
              {featured.source === "assistant" && (
                <span className="assistant-origin">Created from chat</span>
              )}
              <p>{describePattern(featured)}</p>
              <div className="feature-meta">
                <span>
                  <History size={15} />
                  {featured.support_count} repetitions
                </span>
                <span>
                  <Clock3 size={15} />
                  {minutes(featured.backtest.minutes_saved)} potential savings
                </span>
              </div>
              <button
                className="button feature-button"
                onClick={() => openPattern(featured)}
              >
                Explore this pattern
                <ArrowUpRight size={17} />
              </button>
              <span className="feature-footnote">
                <ShieldCheck size={13} />
                Backtested. Ready for your review.
              </span>
            </div>
            <WorkflowPreview key={featured.id} pattern={featured} />
          </motion.article>
          <ActivityTimeline
            patterns={data.patterns}
            openPattern={openPattern}
          />
          <motion.ul
            className="pattern-list"
            layout
            onMouseLeave={() => setHovered(null)}
          >
            <AnimatePresence mode="popLayout">
              {patterns
                .filter((p) => p.id !== featured.id)
                .map((p, index) => (
                  <motion.li
                    className="pattern-row"
                    key={p.id}
                    layout="position"
                    initial={reduce ? false : blurFade.initial}
                    animate={blurFade.animate}
                    exit={{ opacity: 0 }}
                    transition={{
                      duration: 0.35,
                      delay: reduce ? 0 : index * 0.05,
                    }}
                    onMouseEnter={() => setHovered(p.id)}
                  >
                    <AnimatePresence>
                      {hovered === p.id && (
                        // Hover highlight, adapted from Aceternity UI's Card Hover Effect (MIT).
                        <motion.span
                          className="row-highlight"
                          layoutId="pattern-hover"
                          initial={{ opacity: 0 }}
                          animate={{ opacity: 1 }}
                          exit={{ opacity: 0, transition: { delay: 0.1 } }}
                          transition={{
                            type: "spring",
                            stiffness: 500,
                            damping: 40,
                          }}
                        />
                      )}
                    </AnimatePresence>
                    <AppFlow apps={p.apps} />
                    <div className="row-main">
                      <h3>
                        <button onClick={() => openPattern(p)}>{p.name}</button>
                        <Status value={p.status} />
                      </h3>
                      {p.source === "assistant" && (
                        <span className="assistant-origin">
                          Created from chat
                        </span>
                      )}
                      <p>{describePattern(p)}</p>
                    </div>
                    <div className="row-activity">
                      <ActivityBars pattern={p} />
                      <span>
                        {p.support_count}× · {matchRate(p)}% match
                      </span>
                    </div>
                    <span className="row-saving">
                      <Clock3 size={14} />
                      {minutes(p.backtest.minutes_saved)}
                    </span>
                    <button
                      className="row-open"
                      aria-label={`Review ${p.name}`}
                      onClick={() => openPattern(p)}
                    >
                      <ArrowUpRight size={16} />
                    </button>
                  </motion.li>
                ))}
            </AnimatePresence>
          </motion.ul>
        </>
      ) : (
        <Empty
          title="No matching patterns"
          text="Try a different search or select another app."
          icon={Search}
        />
      )}
    </>
  );
}
