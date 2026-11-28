"""Approval-gated simulator. No connector dispatch or external side effects."""
from datetime import datetime, timezone
import hashlib

from fastapi import HTTPException
from sqlalchemy import insert, select, update
from sqlalchemy.exc import IntegrityError

from . import database as db
from .api import StrictBody, describe, find_pattern, read_setting
from .recipes import matches, validate_recipe


class Approval(StrictBody):
    version: int
    acknowledge_wrong_fires: bool = False


class Simulation(StrictBody):
    version: int
    event_id: str


def now():
    return datetime.now(timezone.utc).isoformat()


def guard(conn):
    if read_setting(conn, "workspace")["paused"]:
        raise HTTPException(409, "All automations are paused. Resume before continuing.")


def install_routes(app, engine):
    @app.post("/api/patterns/{pattern_id}/approve")
    def approve(pattern_id: str, body: Approval):
        with engine.begin() as conn:
            guard(conn)
            history, pattern = find_pattern(conn, pattern_id)
            detail = describe(conn, pattern, history)
            if detail["version"] != body.version:
                raise HTTPException(409, "Recipe changed. Review its current version.")
            if detail["backtest"]["wrong_fires"] and not body.acknowledge_wrong_fires:
                raise HTTPException(409, "Acknowledge the wrong fires or refine this recipe before approval.")
            changed = conn.execute(update(db.recipes).where(db.recipes.c.id == pattern_id, db.recipes.c.version == body.version).values(status="shadow"))
            if changed.rowcount != 1:
                raise HTTPException(409, "Recipe changed during approval.")
            return {"status": "shadow", "mode": "demo"}

    @app.post("/api/patterns/{pattern_id}/pause")
    def pause_recipe(pattern_id: str):
        with engine.begin() as conn:
            find_pattern(conn, pattern_id)
            conn.execute(update(db.recipes).where(db.recipes.c.id == pattern_id).values(status="paused"))
        return {"status": "paused"}

    @app.post("/api/patterns/{pattern_id}/simulate")
    def simulate(pattern_id: str, body: Simulation):
        try:
            with engine.begin() as conn:
                guard(conn)
                history, pattern = find_pattern(conn, pattern_id)
                record = conn.execute(select(db.recipes).where(db.recipes.c.id == pattern_id).with_for_update()).mappings().one()
                if record["status"] != "shadow" or record["version"] != body.version:
                    raise HTTPException(409, "Approve the current recipe in shadow mode first.")
                event = next((e for e in history if e.id == body.event_id), None)
                if event is None or not matches(event, record["spec"]):
                    raise HTTPException(422, "This event does not match the recipe.")
                key = hashlib.sha256(f"{pattern_id}:{body.version}:{body.event_id}".encode()).hexdigest()
                existing = conn.execute(select(db.runs.c.data).where(db.runs.c.id == key)).scalar_one_or_none()
                if existing:
                    return existing
                run = {"id": key, "recipe_id": pattern_id, "recipe_name": describe(conn, pattern, history)["name"],
                       "version": body.version, "trigger_event_id": event.id, "trigger": event.to_dict(),
                       "actions": record["spec"]["actions"], "status": "pending", "created_at": now(),
                       "mode": "demo", "result": "Waiting for your confirmation. No apps have been changed."}
                conn.execute(insert(db.runs).values(id=key, recipe_id=pattern_id, data=run))
                return run
        except IntegrityError:
            with engine.begin() as conn:
                return conn.execute(select(db.runs.c.data).where(db.runs.c.id == key)).scalar_one()

    @app.post("/api/runs/{run_id}/{decision}")
    def decide(run_id: str, decision: str):
        if decision not in ("confirm", "dismiss", "undo"):
            raise HTTPException(404, "Unknown run action")
        with engine.begin() as conn:
            row = conn.execute(select(db.runs).where(db.runs.c.id == run_id).with_for_update()).mappings().first()
            if row is None:
                raise HTTPException(404, "Run not found")
            run = dict(row["data"])
            if decision == "confirm":
                guard(conn)
                recipe = conn.execute(select(db.recipes).where(db.recipes.c.id == run["recipe_id"]).with_for_update()).mappings().one()
                if recipe["version"] != run["version"] or recipe["status"] != "shadow":
                    raise HTTPException(409, "Recipe was edited or paused. Review and approve it again.")
                if run["status"] == "completed":
                    return run
                if run["status"] != "pending":
                    raise HTTPException(409, "This run is no longer awaiting confirmation.")
                validate_recipe(recipe["spec"])
                run.update(status="completed", result="Simulation completed. No external actions were sent.")
            elif decision == "dismiss":
                if run["status"] != "pending":
                    raise HTTPException(409, "Only pending runs can be dismissed.")
                run.update(status="dismissed", result="You dismissed this proposal.")
            else:
                if run["status"] != "completed":
                    raise HTTPException(409, "Only completed runs can be undone.")
                reversible = [a for a in run["actions"] if a["op"] != "forward"]
                if not reversible:
                    raise HTTPException(409, "Forwarded messages cannot be recalled.")
                partial = len(reversible) != len(run["actions"])
                run.update(status="partially_undone" if partial else "undone",
                           result="Reversible actions undone in simulation." + (" Forwarded messages cannot be recalled." if partial else ""))
            run["updated_at"] = now()
            conn.execute(update(db.runs).where(db.runs.c.id == run_id).values(data=run))
            return run
