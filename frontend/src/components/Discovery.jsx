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
  Layers3,
  Search,
  ShieldCheck,
  SlidersHorizontal,
  Sparkles,
} from "lucide-react";
import { AnimatedNumber, AppFlow, AppIcon, Empty, Status } from "./ui";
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
      <div className="stats-grid">
        <div className="stat">
          <span className="stat-icon iris">
            <Sparkles size={20} />
          </span>
          <div>
            <span>Opportunities found</span>
            <strong>
              <AnimatedNumber value={data.patterns.length} />
              <small>patterns to explore</small>
            </strong>
          </div>
        </div>
        <div className="stat">
          <span className="stat-icon mint">
            <Clock3 size={20} />
          </span>
          <div>
            <span>Potential time back</span>
            <strong>
              {minutes(data.estimated_minutes)}
              <small>in this history</small>
            </strong>
          </div>
        </div>
        <div className="stat">
          <span className="stat-icon slate">
            <Layers3 size={20} />
          </span>
          <div>
            <span>Activity analyzed</span>
            <strong>
              <AnimatedNumber value={data.event_count} />
              <small>
                across {data.connections.filter((c) => c.connected).length} apps
              </small>
            </strong>
          </div>
        </div>
      </div>
      <div className="section-heading">
        <div className="section-heading-left">
          <h2>Your opportunities</h2>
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
                <Sparkles size={14} />
                EXPLORE YOUR ROUTINES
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
          <motion.div className="pattern-grid" layout>
            <AnimatePresence mode="popLayout">
              {patterns
                .filter((p) => p.id !== featured.id)
                .map((p, index) => (
                  <motion.article
                    className="pattern-card"
                    key={p.id}
                    layout="position"
                    initial={reduce ? false : { opacity: 0, y: 16 }}
                    animate={{ opacity: 1, y: 0 }}
                    exit={{ opacity: 0, scale: 0.97 }}
                    transition={{
                      duration: 0.25,
                      delay: reduce ? 0 : index * 0.045,
                    }}
                    whileHover={
                      reduce
                        ? {}
                        : {
                            y: -6,
                            boxShadow: "0 16px 36px rgba(50,48,106,0.10)",
                          }
                    }
                  >
                    <div className="card-top">
                      <AppFlow apps={p.apps} />
                      <Status value={p.status} />
                    </div>
                    <h3>
                      <button onClick={() => openPattern(p)}>{p.name}</button>
                    </h3>
                    <p>{describePattern(p)}</p>
                    <div className="card-activity">
                      <ActivityBars pattern={p} />
                      <div>
                        <strong>{p.support_count} repetitions</strong>
                        <span>{matchRate(p)}% match rate</span>
                      </div>
                    </div>
                    <div className="card-footer">
                      <span>
                        <Clock3 size={16} />
                        <strong>
                          {minutes(p.backtest.minutes_saved)}
                        </strong>{" "}
                        back
                      </span>
                      <button
                        aria-label={`Explore ${p.name}`}
                        onClick={() => openPattern(p)}
                      >
                        Review
                        <ArrowUpRight size={16} />
                      </button>
                    </div>
                  </motion.article>
                ))}
            </AnimatePresence>
          </motion.div>
        </>
      ) : (
        <Empty
          title="No matching patterns"
          text="Try a different search or select another app."
          icon={Search}
        />
      )}
      <div className="method-note">
        <span>
          <ShieldCheck size={21} />
        </span>
        <div>
          <strong>Your work. Your rules.</strong>
          <p>
            Review the evidence and the backtest. Nothing happens until you
            approve it.
          </p>
        </div>
        <ArrowRight size={18} />
      </div>
    </>
  );
}
