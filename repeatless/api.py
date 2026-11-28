"""Single-workspace, synthetic-data API. No account credentials or external writes."""
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path
import re

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import delete, insert, select, update

from . import database as db
from .backtest import backtest
from .miner import mine
from .models import Event
from .recipes import validate_recipe
from .seed import generate_history

APP_INFO = {
    "gmail": {"name": "Gmail", "description": "Email sender, subject, labels and timestamps"},
    "calendar": {"name": "Google Calendar", "description": "Event titles, times and calendar names"},
    "slack": {"name": "Slack", "description": "Channel names and synthetic message activity"},
}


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


def title_for(pattern):
    actions = pattern.recipe["actions"]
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
    return history, mine(history)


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
    return {**pattern.to_dict(), "name": title_for(pattern), "recipe": spec,
            "version": record["version"], "status": record["status"], "backtest": result,
            "apps": list(dict.fromkeys([spec["trigger"]["app"]] + [a["app"] for a in spec["actions"]])),
            "evidence": [[by_id[id] for id in row] for row in pattern.evidence],
            "wrong_fire_events": [by_id[id] for id in result["wrong_fire_event_ids"]],
            "draft_source": "deterministic"}


def find_pattern(conn, pattern_id):
    history, patterns = get_patterns(conn)
    pattern = next((p for p in patterns if p.id == pattern_id), None)
    if pattern is None:
        raise HTTPException(404, "Pattern not found")
    return history, pattern


def create_app(engine=None):
    engine = engine or db.make_engine()

    @asynccontextmanager
    async def lifespan(app):
        with engine.begin() as conn:
            if conn.execute(select(db.settings.c.id).where(db.settings.c.id == "workspace")).first() is None:
                conn.execute(insert(db.settings).values(id="workspace", data={"paused": False}))
                conn.execute(insert(db.settings).values(id="connections", data={app: True for app in APP_INFO}))
                history, _ = generate_history()
                conn.execute(insert(db.events), [{"id": e.id, "app": e.app, "data": e.to_dict()} for e in history])
                reconcile(conn)
        yield

    app = FastAPI(title="Repeatless", lifespan=lifespan)
    app.state.engine = engine

    @app.get("/api/health")
    def health():
        return {"status": "ok", "mode": "demo"}

    @app.get("/api/workspace")
    def workspace():
        with engine.begin() as conn:
            history, patterns = get_patterns(conn)
            connections = read_setting(conn, "connections")
            items = [describe(conn, p, history) for p in patterns]
            return {"mode": "demo", "paused": read_setting(conn, "workspace")["paused"],
                    "event_count": len(history), "patterns": items,
                    "connections": [{"id": id, **info, "connected": connections[id],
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
            connections = read_setting(conn, "connections")
            connections[app_id] = False
            write_setting(conn, "connections", connections)
            # Delete dependent recipes and their evidence before remining.
            for record in conn.execute(select(db.recipes)).mappings().all():
                spec = record["spec"]
                if spec["trigger"]["app"] == app_id or any(a["app"] == app_id for a in spec["actions"]):
                    conn.execute(delete(db.runs).where(db.runs.c.recipe_id == record["id"]))
                    conn.execute(delete(db.recipes).where(db.recipes.c.id == record["id"]))
            conn.execute(delete(db.events).where(db.events.c.app == app_id))
            reconcile(conn)
        return {"deleted": app_id}

    @app.post("/api/connections/{app_id}/demo")
    def reconnect(app_id: str):
        if app_id not in APP_INFO:
            raise HTTPException(404, "App not found")
        with engine.begin() as conn:
            connections = read_setting(conn, "connections")
            if not connections[app_id]:
                history, _ = generate_history()
                conn.execute(insert(db.events), [{"id": e.id, "app": e.app, "data": e.to_dict()} for e in history if e.app == app_id])
                connections[app_id] = True
                write_setting(conn, "connections", connections)
                reconcile(conn)
        return {"connected": app_id, "mode": "demo"}

    from .execution import install_routes
    install_routes(app, engine)
    frontend = Path(__file__).resolve().parent.parent / "frontend" / "dist"
    if frontend.exists():
        app.mount("/", StaticFiles(directory=frontend, html=True), name="frontend")
    return app
