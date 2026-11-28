"""Daily summary emails you set up yourself (not mined).

Creating a schedule is the approval: it sends one summary from your connected
Gmail at the chosen local time each day. The global pause stops every send,
and the day is claimed before sending so a crash can never send twice.
"""
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
import hashlib
import logging
import re
import secrets

from fastapi import HTTPException
from pydantic import Field
from sqlalchemy import insert, select

from . import connectors
from . import database as db
from .api import StrictBody, read_setting, write_setting

log = logging.getLogger("repeatless")
EMAIL = re.compile(r"[^\s@]+@[^\s@]+\.[^\s@]+")


class NewSchedule(StrictBody):
    to: str = Field(max_length=254)
    time: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    timezone: str = Field(max_length=64)


def load(conn):
    row = conn.execute(select(db.settings.c.data).where(db.settings.c.id == "schedules")).scalar_one_or_none()
    if row is None:
        conn.execute(insert(db.settings).values(id="schedules", data=[]))
        return []
    return row


def local_now(schedule, now):
    return now.astimezone(ZoneInfo(schedule["timezone"]))


def is_due(schedule, now):
    local = local_now(schedule, now)
    return schedule["status"] == "active" and local.strftime("%H:%M") >= schedule["time"] and schedule["last_date"] != local.date().isoformat()


def summary(conn, now):
    since = now - timedelta(days=1)
    events = [e for e in conn.execute(select(db.events.c.data)).scalars() if e["features"].get("live") and datetime.fromisoformat(e["occurred_at"]) >= since]
    runs = [r for r in conn.execute(select(db.runs.c.data)).scalars() if datetime.fromisoformat(r["created_at"]) >= since]
    by_app = {app: sum(e["app"] == app for e in events) for app in ("gmail", "calendar", "slack")}
    lines = [f"In the last 24 hours Repeatless saw {len(events)} new events from your connected accounts:",
             *(f"- {name}: {by_app[app]}" for app, name in (("gmail", "Gmail"), ("calendar", "Google Calendar"), ("slack", "Slack")) if by_app[app]),
             "", f"Runs: {sum(r['status'] == 'completed' for r in runs)} completed, {sum(r['status'] == 'pending' for r in runs)} waiting for your review.",
             "", "Sent by a daily summary you set up in Repeatless. Pause or delete it on the Automations page."]
    return "\n".join(lines)


def send(engine, schedule_id, now, forced=False):
    """Claim today, record the run, then send. Returns the run or None if nothing was due."""
    with engine.begin() as conn:
        items = load(conn)
        schedule = next((s for s in items if s["id"] == schedule_id), None)
        if schedule is None:
            raise HTTPException(404, "Schedule not found")
        if read_setting(conn, "workspace")["paused"]:
            if forced:
                raise HTTPException(409, "All automations are paused. Resume before continuing.")
            return None
        if not forced and not is_due(schedule, now):
            return None
        day = local_now(schedule, now).date().isoformat()
        if not forced:
            schedule["last_date"] = day
            write_setting(conn, "schedules", items)
        subject = f"Repeatless daily summary – {local_now(schedule, now):%d %b %Y}"
        body = summary(conn, now)
        key = hashlib.sha256(f"{schedule_id}:{day}:{now.isoformat() if forced else ''}".encode()).hexdigest()
        run = {"id": key, "recipe_id": schedule_id, "recipe_name": f"Daily summary to {schedule['to']}", "version": 1,
               "kind": "schedule", "trigger_event_id": f"schedule:{day}", "trigger": None, "mode": "live",
               "actions": [{"app": "gmail", "op": "send_summary", "to": schedule["to"]}],
               "status": "executing", "created_at": now.isoformat(), "updated_at": now.isoformat(), "result": "Sending…"}
        conn.execute(insert(db.runs).values(id=key, recipe_id=schedule_id, data=run))
    try:
        with engine.begin() as conn:
            connectors.send_email(conn, schedule["to"], subject, body)
        run.update(status="completed", result=f"Sent “{subject}” to {schedule['to']}. Sent emails cannot be recalled.")
    except Exception as failure:
        log.warning("Schedule %s failed: %s", schedule_id, failure)
        run.update(status="failed", result=f"Could not send: {str(failure)[:200]}")
    run["updated_at"] = datetime.now(timezone.utc).isoformat()
    with engine.begin() as conn:
        conn.execute(db.runs.update().where(db.runs.c.id == key).values(data=run))
    return run


def run_due(engine, now=None):
    now = now or datetime.now(timezone.utc)
    with engine.begin() as conn:
        due = [s["id"] for s in load(conn) if is_due(s, now)]
    return [run for run in (send(engine, sid, now) for sid in due) if run]


def install_routes(app, engine):
    app.state.run_schedules = lambda: run_due(engine)

    def update_status(schedule_id, status):
        with engine.begin() as conn:
            items = load(conn)
            schedule = next((s for s in items if s["id"] == schedule_id), None)
            if schedule is None:
                raise HTTPException(404, "Schedule not found")
            if status is None:
                items.remove(schedule)
            else:
                schedule["status"] = status
            write_setting(conn, "schedules", items)
        return {"id": schedule_id, "status": status or "deleted"}

    @app.post("/api/schedules")
    def create(body: NewSchedule):
        to = body.to.strip().lower()
        if not EMAIL.fullmatch(to):
            raise HTTPException(422, "Enter a complete email address")
        try:
            ZoneInfo(body.timezone)
        except (ZoneInfoNotFoundError, ValueError):
            raise HTTPException(422, "Unknown time zone")
        now = datetime.now(timezone.utc)
        with engine.begin() as conn:
            if "gmail" not in connectors.live_apps(conn):
                raise HTTPException(409, "Connect Gmail with your real account first.")
            items = load(conn)
            if len(items) >= 10:
                raise HTTPException(409, "You can have up to 10 scheduled emails.")
            schedule = {"id": "schedule-" + secrets.token_hex(6), "to": to, "time": body.time, "timezone": body.timezone,
                        "status": "active", "created_at": now.isoformat(), "last_date": None}
            if is_due(schedule, now):  # Created after today's time: first send is tomorrow.
                schedule["last_date"] = local_now(schedule, now).date().isoformat()
            items.append(schedule)
            write_setting(conn, "schedules", items)
        return schedule

    @app.post("/api/schedules/{schedule_id}/{action}")
    def change(schedule_id: str, action: str):
        if action == "send-now":
            return send(engine, schedule_id, datetime.now(timezone.utc), forced=True)
        if action not in ("pause", "resume"):
            raise HTTPException(404, "Unknown schedule action")
        return update_status(schedule_id, "paused" if action == "pause" else "active")

    @app.delete("/api/schedules/{schedule_id}")
    def remove(schedule_id: str):
        return update_status(schedule_id, None)
