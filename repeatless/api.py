"""Single-workspace API: synthetic demo data, or real accounts connected with OAuth."""
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path
import logging
import os
import re
import secrets
import threading
import time

from fastapi import FastAPI, HTTPException
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import delete, insert, select, update

from . import connectors, drafting
from . import database as db
from .backtest import backtest
from .miner import Pattern, mine, mine_daily
from .models import Event
from .recipes import validate_recipe
from .seed import generate_history

APP_INFO = {
    "gmail": {"name": "Gmail", "description": "Email sender, subject, labels and timestamps"},
    "calendar": {"name": "Google Calendar", "description": "Event titles, times and calendar names"},
    "slack": {"name": "Slack", "description": "Channel names and messages you sent"},
}
log = logging.getLogger("repeatless")


class StrictBody(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Refinement(StrictBody):
    excluded_senders: list[str] = Field(default_factory=list, max_length=20)
    version: int = Field(ge=1)


class Pause(StrictBody):
    paused: bool


def read_setting(conn, key):
    return conn.execute(select(db.settings.c.data).where(db.settings.c.id == key)).scalar_one()


def write_setting(conn, key, data):
    conn.execute(update(db.settings).where(db.settings.c.id == key).values(data=data))


def load_events(conn):
    output = []
    for data in conn.execute(select(db.events.c.data)).scalars():
        output.append(Event(**{**data, "occurred_at": datetime.fromisoformat(data["occurred_at"])}))
    return output


def insert_events(conn, events):
    """Insert events not stored yet; returns the newly stored ones."""
    known = set(conn.execute(select(db.events.c.id)).scalars())
    fresh = [e for e in events if e.id not in known]
    if fresh:
        conn.execute(insert(db.events), [{"id": e.id, "app": e.app, "data": e.to_dict()} for e in fresh])
    return fresh


def remove_app_data(conn, app_id):
    """Delete an app's events and every recipe and run that depends on it."""
    for record in conn.execute(select(db.recipes)).mappings().all():
        spec = record["spec"]
        if spec["trigger"]["app"] == app_id or any(a["app"] == app_id for a in spec["actions"]):
            conn.execute(delete(db.runs).where(db.runs.c.recipe_id == record["id"]))
            conn.execute(delete(db.recipes).where(db.recipes.c.id == record["id"]))
    conn.execute(delete(db.events).where(db.events.c.app == app_id))


def draft_missing(engine):
    """Call GPT once per pattern that has no stored draft (NFR-10)."""
    if not drafting.available():
        return
    with engine.begin() as conn:
        history, patterns = get_patterns(conn)
        done = set(conn.execute(select(db.drafts.c.id)).scalars())
        todo = [(p, backtest(p.recipe, history, p.user_id, [row[0] for row in p.evidence])) for p in patterns if p.id not in done]
    by_id = {e.id: e for e in history}
    for pattern, result in todo:
        examples = [{k: by_id[i].field(k) for k in ("from_domain", "subject_template", "calendar_name", "title") if by_id[i].field(k)}
                    for i in pattern.trigger_event_ids[:3]]
        try:
            draft = drafting.draft(pattern, result, examples)
        except Exception as error:  # Deterministic names remain; retry on next startup.
            drafting.last_error = str(error)[:300]
            log.warning("GPT drafting failed for %s: %s", pattern.id, error)
            continue
        drafting.last_error = None
        with engine.begin() as conn:
            conn.execute(delete(db.drafts).where(db.drafts.c.id == pattern.id))
            conn.execute(insert(db.drafts).values(id=pattern.id, data={k: draft[k] for k in ("name", "explanation", "model")}))
            # Replace the mined spec only while it is still the untouched first draft.
            conn.execute(update(db.recipes).where(db.recipes.c.id == pattern.id, db.recipes.c.version == 1,
                                                  db.recipes.c.status == "draft").values(spec=draft["recipe"]))


def title_for(pattern):
    actions = pattern.recipe["actions"]
    if pattern.recipe["trigger"]["app"] == "schedule":
        return pattern.name[0].upper() + pattern.name[1:]
    if any(a["op"] == "forward" for a in actions):
        return "Keep invoices moving"
    if any(a["op"] == "create_event" for a in actions):
        return "Make room for a meeting"
    if any(a["op"] == "archive" for a in actions):
        return "Clear the daily digest"
    if pattern.recipe["trigger"]["app"] == "calendar":
        return "Keep the standup in sync"
    return "Share the client update"


def get_patterns(conn):
    history = load_events(conn)
    patterns = mine(history) + mine_daily(history, datetime.now().astimezone().tzinfo)
    for record in conn.execute(select(db.recipes, db.drafts.c.data).join(db.drafts, db.recipes.c.id == db.drafts.c.id)).mappings():
        if record["data"].get("source") != "assistant":
            continue
        result = backtest(record["spec"], history, "demo")
        pattern = Pattern(record["id"], "demo", record["data"]["name"], result["matched"],
                          result["matched"] / max(result["would_fire"], 1), 0, record["spec"], [], [])
        pattern.source = "assistant"
        patterns.append(pattern)
    return history, patterns


def reconcile(conn):
    _, patterns = get_patterns(conn)
    ids = {p.id for p in patterns}
    existing = set(conn.execute(select(db.recipes.c.id)).scalars())
    for pattern in patterns:
        if pattern.id not in existing:
            conn.execute(insert(db.recipes).values(id=pattern.id, version=1, status="draft", spec=pattern.recipe))
    removed = existing - ids
    if removed:
        conn.execute(delete(db.runs).where(db.runs.c.recipe_id.in_(removed)))
        conn.execute(delete(db.recipes).where(db.recipes.c.id.in_(removed)))


def describe(conn, pattern, history):
    record = conn.execute(select(db.recipes).where(db.recipes.c.id == pattern.id)).mappings().one()
    spec = record["spec"]
    expected = [row[0] for row in pattern.evidence]
    result = backtest(spec, history, pattern.user_id, expected)
    by_id = {e.id: e.to_dict() for e in history}
    live = any(by_id[id]["features"].get("live") for id in pattern.trigger_event_ids)
    draft = conn.execute(select(db.drafts.c.data).where(db.drafts.c.id == pattern.id)).scalar_one_or_none()
    name = draft["name"] if draft else title_for(pattern) if not live or spec["trigger"]["app"] == "schedule" else pattern.name.capitalize()
    source = (draft or {}).get("source", "mined")
    if source == "assistant":
        needed = {spec["trigger"]["app"]} | {a["app"] for a in spec["actions"]}
        live = needed - {"schedule"} <= connectors.live_apps(conn)
    return {**pattern.to_dict(), "source": source, "name": name, "recipe": spec, "live": live,
            "explanation": draft["explanation"] if draft else None,
            "schedule_timezone": str(datetime.now().astimezone().tzinfo) if spec["trigger"]["app"] == "schedule" else None,
            "version": record["version"], "status": record["status"], "backtest": result,
            "apps": list(dict.fromkeys([spec["trigger"]["app"]] + [a["app"] for a in spec["actions"]])),
            "evidence": [[by_id[id] for id in row] for row in pattern.evidence],
            "wrong_fire_events": [by_id[id] for id in result["wrong_fire_event_ids"] if id in by_id],
            "draft_source": "gpt" if draft else "deterministic", "draft_model": draft and draft["model"]}


def find_pattern(conn, pattern_id):
    history, patterns = get_patterns(conn)
    pattern = next((p for p in patterns if p.id == pattern_id), None)
    if pattern is None:
        raise HTTPException(404, "Pattern not found")
    return history, pattern


def poll(app, seconds):
    """FR-04 shortcut: poll connected accounts instead of Pub/Sub and Events API push.

    Runs in demo mode too, so the clock still fires daily recipes (as simulations)."""
    while True:
        time.sleep(seconds)
        try:
            app.state.sync()
        except Exception as error:
            log.warning("Background sync failed: %s", error)


def create_app(engine=None):
    real_server = engine is None
    if real_server:
        connectors.load_env()  # Real server only; tests pass their own engine and never read .env.
        engine = db.make_engine()

    @asynccontextmanager
    async def lifespan(app):
        with engine.begin() as conn:
            if conn.execute(select(db.settings.c.id).where(db.settings.c.id == "workspace")).first() is None:
                conn.execute(insert(db.settings).values(id="workspace", data={"paused": False}))
                conn.execute(insert(db.settings).values(id="connections", data={app: True for app in APP_INFO}))
                history, _ = generate_history()
                conn.execute(insert(db.events), [{"id": e.id, "app": e.app, "data": e.to_dict()} for e in history])
            reconcile(conn)
        threading.Thread(target=draft_missing, args=(engine,), daemon=True).start()
        if real_server:
            threading.Thread(target=poll, args=(app, int(os.environ.get("SYNC_SECONDS", "60"))), daemon=True).start()
        yield

    app = FastAPI(title="Repeatless", lifespan=lifespan)
    app.state.engine = engine
    app.state.oauth = {}  # shortcut: in-memory OAuth state; fine for one local process, use a store when scaled out
    app.state.notice = None

    @app.get("/api/health")
    def health():
        return {"status": "ok", "mode": "demo"}

    @app.get("/api/workspace")
    def workspace():
        with engine.begin() as conn:
            history, patterns = get_patterns(conn)
            connections = read_setting(conn, "connections")
            items = [describe(conn, p, history) for p in patterns]
            live = connectors.live_apps(conn)
            notice, app.state.notice = app.state.notice, None
            return {"mode": "live" if live else "demo", "paused": read_setting(conn, "workspace")["paused"],
                    "event_count": len(history), "patterns": items, "notice": notice,
                    "gpt": {"available": drafting.available(), "model": drafting.model(), "error": drafting.last_error},
                    "connections": [{"id": id, **info, "connected": connections[id], "live": id in live,
                                     "oauth_configured": connectors.configured(id), "scopes": connectors.SCOPE_TEXT[id],
                                     "event_count": sum(e.app == id for e in history)} for id, info in APP_INFO.items()],
                    "estimated_minutes": round(sum(p["backtest"]["minutes_saved"] for p in items), 1),
                    "runs": sorted(conn.execute(select(db.runs.c.data)).scalars(), key=lambda r: r["created_at"], reverse=True)}

    @app.get("/api/patterns/{pattern_id}")
    def detail(pattern_id: str):
        with engine.begin() as conn:
            history, pattern = find_pattern(conn, pattern_id)
            return describe(conn, pattern, history)

    @app.patch("/api/patterns/{pattern_id}/recipe")
    def refine(pattern_id: str, body: Refinement):
        if any(not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", sender) for sender in body.excluded_senders):
            raise HTTPException(422, "Enter complete email addresses")
        with engine.begin() as conn:
            history, pattern = find_pattern(conn, pattern_id)
            record = conn.execute(select(db.recipes).where(db.recipes.c.id == pattern_id).with_for_update()).mappings().one()
            if body.version != record["version"]:
                raise HTTPException(409, "This recipe changed. Refresh before editing.")
            spec = {**record["spec"], "conditions": ([{"field": "from_email", "op": "not_in", "value": sorted(set(body.excluded_senders))}] if body.excluded_senders else [])}
            validate_recipe(spec)
            changed = conn.execute(update(db.recipes).where(db.recipes.c.id == pattern_id, db.recipes.c.version == body.version).values(spec=spec, version=body.version + 1, status="draft"))
            if changed.rowcount != 1:
                raise HTTPException(409, "This recipe changed. Refresh before editing.")
            return describe(conn, pattern, history)

    @app.patch("/api/workspace")
    def pause(body: Pause):
        with engine.begin() as conn:
            write_setting(conn, "workspace", {"paused": body.paused})
        return {"paused": body.paused}

    @app.delete("/api/connections/{app_id}")
    def disconnect(app_id: str):
        if app_id not in APP_INFO:
            raise HTTPException(404, "App not found")
        with engine.begin() as conn:
            if app_id in connectors.live_apps(conn):
                connectors.revoke(app_id, connectors.load_token(conn, app_id, refresh=False))
                conn.execute(delete(db.credentials).where(db.credentials.c.id == app_id))
            connections = read_setting(conn, "connections")
            connections[app_id] = False
            write_setting(conn, "connections", connections)
            remove_app_data(conn, app_id)
            reconcile(conn)
        return {"deleted": app_id}

    @app.get("/api/oauth/{app_id}/start")
    def oauth_start(app_id: str):
        if app_id not in APP_INFO:
            raise HTTPException(404, "App not found")
        if not connectors.configured(app_id):
            prefix = connectors.provider(app_id).upper()
            raise HTTPException(409, f"Add {prefix}_CLIENT_ID and {prefix}_CLIENT_SECRET to .env, then restart.")
        now = time.time()
        app.state.oauth = {k: v for k, v in app.state.oauth.items() if now - v[1] < 600}
        state = secrets.token_urlsafe(24)
        app.state.oauth[state] = (app_id, now)
        return RedirectResponse(connectors.authorize_url(app_id, state))

    @app.get("/api/oauth/callback")
    def oauth_callback(state: str = "", code: str = "", error: str = ""):
        app_id, started = app.state.oauth.pop(state, (None, 0))
        if app_id is None or time.time() - started > 600:
            app.state.notice = "That connection link expired. Please connect again."
            return RedirectResponse("/?view=Connections")
        if error or not code:
            app.state.notice = f"{APP_INFO[app_id]['name']} connection was cancelled."
            return RedirectResponse("/?view=Connections")
        try:
            token = connectors.exchange(app_id, code)
            events = connectors.fetch(app_id, token)
        except Exception as failure:
            log.warning("OAuth for %s failed: %s", app_id, failure)
            app.state.notice = f"Could not connect {APP_INFO[app_id]['name']}: {str(failure)[:200]}"
            return RedirectResponse("/?view=Connections")
        with engine.begin() as conn:
            connectors.save_token(conn, app_id, token)
            remove_app_data(conn, app_id)  # Replace synthetic history with the real 30-day backfill.
            insert_events(conn, events)
            connections = read_setting(conn, "connections")
            connections[app_id] = True
            write_setting(conn, "connections", connections)
            reconcile(conn)
        threading.Thread(target=draft_missing, args=(engine,), daemon=True).start()
        app.state.notice = f"{APP_INFO[app_id]['name']} connected. Imported {len(events)} events from the last 30 days."
        return RedirectResponse("/?view=Connections")

    @app.post("/api/connections/{app_id}/demo")
    def reconnect(app_id: str):
        if app_id not in APP_INFO:
            raise HTTPException(404, "App not found")
        with engine.begin() as conn:
            connections = read_setting(conn, "connections")
            if not connections[app_id] and app_id not in connectors.live_apps(conn):
                history, _ = generate_history()
                conn.execute(insert(db.events), [{"id": e.id, "app": e.app, "data": e.to_dict()} for e in history if e.app == app_id])
                connections[app_id] = True
                write_setting(conn, "connections", connections)
                reconcile(conn)
        return {"connected": app_id, "mode": "demo"}

    from .assistant import install_routes as install_assistant
    install_assistant(app, engine)
    from .execution import install_routes
    install_routes(app, engine)
    frontend = Path(__file__).resolve().parent.parent / "frontend" / "dist"
    if frontend.exists():
        app.mount("/", StaticFiles(directory=frontend, html=True), name="frontend")
    return app
