export const appNames = {
  gmail: "Gmail",
  calendar: "Calendar",
  slack: "Slack",
  schedule: "Schedule",
};
export const triggerText = (t) =>
  t.app === "schedule"
    ? `${t.filter.days === "weekdays" ? "Every weekday" : "Every day"} at ${t.filter.time}`
    : t.app === "gmail"
      ? "When an email arrives"
      : "When a calendar event ends";
export const descriptions = {
  "Keep invoices moving":
    "Give every invoice a clear path from your inbox to the finance team.",
  "Make room for a meeting":
    "Turn incoming meeting requests into calendar holds, without switching tabs.",
  "Clear the daily digest":
    "Keep recurring newsletters organized and give your inbox room to breathe.",
  "Keep the standup in sync":
    "Bring the team’s updates together after your daily standup.",
  "Share the client update":
    "Get new client reports to the people who need them, right in Slack.",
};
export const actionLabel = (a) =>
  ({
    add_label: `Add “${a.label}” label`,
    forward: `Forward to ${a.to}`,
    archive: "Archive email",
    create_event: `Create “${a.title}” · ${a.duration_minutes} min`,
    post_message: `Post in ${a.channel}`,
    send_email: `Email ${a.to}: “${a.subject}”`,
  })[a.op];
export const minutes = (n) =>
  n >= 60
    ? `${Math.floor(n / 60)}h ${Math.round(n % 60)}m`
    : `${Number(n.toFixed(1))} min`;
export const date = (value) =>
  new Date(value).toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  });
export const matchRate = (p) =>
  Math.round((p.backtest.matched / Math.max(p.backtest.would_fire, 1)) * 100);
export const describePattern = (p) =>
  p.explanation ||
  descriptions[p.name] ||
  p.recipe.actions.map(actionLabel).join(", then ") + ".";

export async function request(path, method = "GET", body) {
  const response = await fetch("/api" + path, {
    method,
    headers: body === undefined ? {} : { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (!response.ok) {
    const error = await response.json().catch(() => ({}));
    throw new Error(
      typeof error.detail === "string"
        ? error.detail
        : "Something went wrong. Please try again.",
    );
  }
  return response.json();
}
