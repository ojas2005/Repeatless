"""Approval-gated execution.

Historical replays are always simulated. Proposals created by syncing NEW
activity from connected accounts run real actions, but only after the user
confirms them (shadow) or after the user switched the recipe to live. The
global pause is checked before every single dispatch.
"""
from datetime import datetime, timezone
from typing import Literal
import hashlib
import logging

from fastapi import HTTPException
from sqlalchemy import insert, select, update
from sqlalchemy.exc import IntegrityError

from . import connectors
from .assistant import capabilities, ensure_capabilities, UnsafeDraft
from . import database as db
from .api import StrictBody, describe, find_pattern, get_patterns, insert_events, read_setting, reconcile
from .models import Event
from .recipes import matches, validate_recipe

log = logging.getLogger("repeatless")


class Approval(StrictBody):
    version: int
    acknowledge_wrong_fires: bool = False
    mode: Literal["shadow", "live"] = "shadow"


class Simulation(StrictBody):
    version: int
    event_id: str


def now():
    return datetime.now(timezone.utc).isoformat()


def guard(conn):
    if read_setting(conn, "workspace")["paused"]:
        raise HTTPException(409, "All automations are paused. Resume before continuing.")


def save(conn, run):
    run["updated_at"] = now()
    conn.execute(update(db.runs).where(db.runs.c.id == run["id"]).values(data=run))
    return run


def propose(conn, pattern, history, record, event, mode):
    """Create (or return) the one run for this recipe version and trigger event."""
    key = hashlib.sha256(f"{pattern.id}:{record['version']}:{event.id}".encode()).hexdigest()
    existing = conn.execute(select(db.runs.c.data).where(db.runs.c.id == key)).scalar_one_or_none()
    if existing:
        return existing
    live = mode == "live"
    run = {"id": key, "recipe_id": pattern.id, "recipe_name": describe(conn, pattern, history)["name"],
           "version": record["version"], "trigger_event_id": event.id, "trigger": event.to_dict(),
           "actions": record["spec"]["actions"], "status": "pending", "created_at": now(), "mode": mode,
           "result": "Waiting for your confirmation. Confirming will act on your real accounts." if live
           else "Waiting for your confirmation. No apps have been changed."}
    conn.execute(insert(db.runs).values(id=key, recipe_id=pattern.id, data=run))
    return run


def clock_event(user_id, spec, day, tz):
    """The synthetic trigger for one scheduled day of a daily recipe."""
    hour, minute = map(int, spec["trigger"]["filter"]["time"].split(":"))
    at = datetime.combine(day, datetime.min.time(), tz).replace(hour=hour, minute=minute)
    return Event(f"schedule:{day}", user_id, "me", "schedule", "daily", f"schedule:{day}", at,
                 {**spec["trigger"]["filter"], "live": True})


def local_now():
    return datetime.now().astimezone()


def due_today(spec, now):
    rule, time = spec["trigger"]["filter"]["days"], spec["trigger"]["filter"]["time"]
    return (rule == "daily" or now.weekday() < 5) and now.strftime("%H:%M") >= time


def install_routes(app, engine):
    def lock_pending(conn, run_id):
        row = conn.execute(select(db.runs).where(db.runs.c.id == run_id).with_for_update()).mappings().first()
        if row is None:
            raise HTTPException(404, "Run not found")
        run = dict(row["data"])
        recipe = conn.execute(select(db.recipes).where(db.recipes.c.id == run["recipe_id"]).with_for_update()).mappings().first()
        return run, recipe

    def check_confirmable(conn, run, recipe):
        guard(conn)
        if recipe is None or recipe["version"] != run["version"] or recipe["status"] not in ("shadow", "live"):
            raise HTTPException(409, "Recipe was edited or paused. Review and approve it again.")
        if run["status"] != "pending":
            raise HTTPException(409, "This run is no longer awaiting confirmation.")
        validate_recipe(recipe["spec"])
        metadata = conn.execute(select(db.drafts.c.data).where(db.drafts.c.id == recipe["id"])).scalar_one_or_none()
        if (metadata or {}).get("source") == "assistant":
            try:
                ensure_capabilities(recipe["spec"], capabilities(conn))
            except UnsafeDraft as error:
                raise HTTPException(409, str(error))

    def run_live(run_id):
        """Mark executing first so a crash can never send the same action twice."""
        with engine.begin() as conn:
            run, recipe = lock_pending(conn, run_id)
            if run["status"] in ("completed", "executing"):
                return run
            check_confirmable(conn, run, recipe)
            run["status"] = "executing"
            save(conn, run)
        trigger = Event(**{**run["trigger"], "occurred_at": datetime.fromisoformat(run["trigger"]["occurred_at"])})
        results, error = [], None
        for action in run["actions"]:
            try:
                with engine.begin() as conn:
                    guard(conn)  # The pause switch overrides every dispatch, even mid-run.
                    results.append({"status": "done", "undo": connectors.execute(conn, action, trigger)})
            except Exception as failure:
                error = failure.detail if isinstance(failure, HTTPException) else str(failure)[:300]
                log.warning("Run %s failed: %s", run_id, error)
                break
        results += [{"status": "not_run", "undo": None}] * (len(run["actions"]) - len(results))
        done = sum(r["status"] == "done" for r in results)
        run.update(action_results=results, status="failed" if error else "completed",
                   result=f"{done} of {len(results)} actions completed, then stopped: {error}" if error
                   else "Done. These actions ran on your real accounts.")
        with engine.begin() as conn:
            return save(conn, run)

    def sync():
        """Import new activity from connected accounts and propose runs for approved recipes."""
        with engine.begin() as conn:
            apps = connectors.live_apps(conn)
            tokens = {a: connectors.load_token(conn, a) for a in apps}
        fetched = []
        for app_id in apps:
            fetched += connectors.fetch(app_id, tokens[app_id], days=2)
        auto, proposals = [], 0
        local = local_now()
        with engine.begin() as conn:
            fresh = insert_events(conn, fetched)
            reconcile(conn)
            if read_setting(conn, "workspace")["paused"]:
                return {"new_events": len(fresh), "proposals": 0}
            history, patterns = get_patterns(conn)
            for record in conn.execute(select(db.recipes).where(db.recipes.c.status.in_(("shadow", "live")))).mappings().all():
                pattern = next((p for p in patterns if p.id == record["id"]), None)
                if pattern is None:
                    continue
                if getattr(pattern, "source", None) == "assistant":
                    try:
                        ensure_capabilities(record["spec"], capabilities(conn))
                    except UnsafeDraft:
                        continue
                apps_needed = {a["app"] for a in record["spec"]["actions"]}
                mode = "live" if apps_needed <= apps else "demo"
                candidates = fresh
                if record["spec"]["trigger"]["app"] == "schedule":  # The clock is the trigger; one run per day.
                    candidates = [clock_event(pattern.user_id, record["spec"], local.date(), local.tzinfo)] if due_today(record["spec"], local) else []
                for event in candidates:
                    if event.features.get("live") and matches(event, record["spec"]):
                        run = propose(conn, pattern, history, record, event, mode)
                        proposals += 1
                        if record["status"] == "live" and mode == "live" and run["status"] == "pending":
                            auto.append(run["id"])
        for run_id in auto:
            run_live(run_id)
        return {"new_events": len(fresh), "proposals": proposals, "ran": len(auto)}

    app.state.sync = sync

    @app.post("/api/sync")
    def sync_now():
        try:
            return sync()
        except Exception as failure:
            raise HTTPException(502, f"Sync failed: {str(failure)[:200]}")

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
            if detail.get("source") == "assistant":
                try:
                    ensure_capabilities(detail["recipe"], capabilities(conn))
                except UnsafeDraft as error:
                    raise HTTPException(409, str(error))
            if body.mode == "live":
                if detail["status"] not in ("shadow", "live"):
                    raise HTTPException(409, "Run this recipe in shadow mode before switching it to live.")
                if not (set(detail["apps"]) - {"schedule"}) <= connectors.live_apps(conn):
                    raise HTTPException(409, "Connect every app this recipe uses with your real account first.")
            changed = conn.execute(update(db.recipes).where(db.recipes.c.id == pattern_id, db.recipes.c.version == body.version).values(status=body.mode))
            if changed.rowcount != 1:
                raise HTTPException(409, "Recipe changed during approval.")
            return {"status": body.mode}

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
                if record["status"] not in ("shadow", "live") or record["version"] != body.version:
                    raise HTTPException(409, "Approve the current recipe in shadow mode first.")
                event = next((e for e in history if e.id == body.event_id), None)
                if event is None and body.event_id.startswith("schedule:") and record["spec"]["trigger"]["app"] == "schedule":
                    try:
                        day = datetime.fromisoformat(body.event_id.split(":", 1)[1]).date()
                    except ValueError:
                        raise HTTPException(422, "Unknown scheduled day.")
                    event = clock_event(pattern.user_id, record["spec"], day, datetime.now().astimezone().tzinfo)
                if event is None or not matches(event, record["spec"]):
                    raise HTTPException(422, "This event does not match the recipe.")
                return propose(conn, pattern, history, record, event, "demo")  # Replays never touch real accounts.
        except IntegrityError:
            with engine.begin() as conn:
                key = hashlib.sha256(f"{pattern_id}:{body.version}:{body.event_id}".encode()).hexdigest()
                return conn.execute(select(db.runs.c.data).where(db.runs.c.id == key)).scalar_one()

    @app.post("/api/runs/{run_id}/{decision}")
    def decide(run_id: str, decision: str):
        if decision not in ("confirm", "dismiss", "undo"):
            raise HTTPException(404, "Unknown run action")
        with engine.begin() as conn:
            run, recipe = lock_pending(conn, run_id)
            if decision == "confirm":
                if run["status"] == "completed":
                    guard(conn)
                    return run
                check_confirmable(conn, run, recipe)
                if run["mode"] != "live":
                    run.update(status="completed", result="Simulation completed. No external actions were sent.")
                    return save(conn, run)
            elif decision == "dismiss":
                if run["status"] != "pending":
                    raise HTTPException(409, "Only pending runs can be dismissed.")
                run.update(status="dismissed", result="You dismissed this proposal.")
                return save(conn, run)
            else:
                if run["status"] != "completed" and not (run["status"] == "failed" and run.get("action_results")):
                    raise HTTPException(409, "Only completed runs can be undone.")
                if run["mode"] != "live":
                    reversible = [a for a in run["actions"] if a["op"] not in ("forward", "send_email")]
                    if not reversible:
                        raise HTTPException(409, "Sent and forwarded emails cannot be recalled.")
                    partial = len(reversible) != len(run["actions"])
                    run.update(status="partially_undone" if partial else "undone",
                               result="Reversible actions undone in simulation." + (" Sent and forwarded emails cannot be recalled." if partial else ""))
                    return save(conn, run)
                undoable = [(a, r) for a, r in zip(run["actions"], run["action_results"]) if r["status"] == "done" and r["undo"]]
                if not undoable:
                    raise HTTPException(409, "Nothing here can be undone. Sent and forwarded emails cannot be recalled.")
                for action, result in undoable:
                    connectors.undo(conn, action, result["undo"])
                    result["status"] = "undone"
                kept = any(r["status"] == "done" for r in run["action_results"])
                run.update(status="partially_undone" if kept else "undone",
                           result="Undone on your real accounts." + (" Sent and forwarded emails cannot be recalled." if kept else ""))
                return save(conn, run)
        return run_live(run_id)
