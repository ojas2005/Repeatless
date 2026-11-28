from datetime import datetime, timedelta

from .miner import action_from_event, daily_actions, following_actions, habit_key, last_day, on_time, schedule_days, signature
from .recipes import ACTION_MINUTES, matches, validate_recipe


def backtest(spec, events, user_id, expected_trigger_ids=(), window_minutes=30, tz=None):
    """Misses are known positive examples skipped by the trigger/conditions.

    Wrong fires include incomplete or different historical action sequences.
    Savings credit only matched history; they are estimates, not measured time.
    """
    validate_recipe(spec)
    if window_minutes <= 0:
        raise ValueError("Invalid backtest window")
    events = [e for e in events if e.user_id == user_id]
    if spec["trigger"]["app"] == "schedule":
        return backtest_daily(spec, events, user_id, set(expected_trigger_ids), tz)
    expected = set(expected_trigger_ids)
    fired, matched, wrong = [], [], []
    wanted = [signature(action) for action in spec["actions"]]
    for event in events:
        if not matches(event, spec):
            continue
        fired.append(event.id)
        observed = [signature(a) for _, a in following_actions(event, events, window_minutes)]
        # Require the entire ordered chain, including repeated actions.
        (matched if observed == wanted else wrong).append(event.id)
    minutes = sum(ACTION_MINUTES[a["op"]] for a in spec["actions"])
    return {"would_fire": len(fired), "matched": len(matched), "wrong_fires": len(wrong),
            "misses": len(expected - set(fired)), "minutes_saved": round(len(matched) * minutes, 2),
            "fired_event_ids": fired, "wrong_fire_event_ids": wrong,
            "missed_event_ids": sorted(expected - set(fired)), "window_minutes": window_minutes}


def backtest_daily(spec, events, user_id, expected, tz=None):
    """Each scheduled day either matches the habit (on time) or is a wrong fire."""
    tz = tz or datetime.now().astimezone().tzinfo
    rule, time = spec["trigger"]["filter"]["days"], spec["trigger"]["filter"]["time"]
    if not expected or len(spec["actions"]) > 1:
        return backtest_schedule(spec, events, user_id, expected, tz)
    seen = daily_actions(events, tz).get((user_id, habit_key(spec["actions"][0])), {})
    hits = {d: v for d, v in seen.items() if on_time(v[0], time)}
    days = schedule_days(min(hits), last_day(events, tz, time), rule) if hits else []
    fired = [f"schedule:{d}" for d in days]
    wrong = [f"schedule:{d}" for d in days if d not in hits]
    matched_ids = {v[1].id for d, v in hits.items() if d in days}
    minutes = ACTION_MINUTES[spec["actions"][0]["op"]] * len(spec["actions"])
    return {"would_fire": len(fired), "matched": len(fired) - len(wrong), "wrong_fires": len(wrong),
            "misses": len(expected - matched_ids), "minutes_saved": round((len(fired) - len(wrong)) * minutes, 2),
            "fired_event_ids": fired, "wrong_fire_event_ids": wrong,
            "missed_event_ids": sorted(expected - matched_ids), "window_minutes": 0}


def backtest_schedule(spec, events, user_id, expected, tz):
    """Unmined schedules replay the whole available history, including days with no matches.

    A match requires all requested actions, in order, by one actor around the scheduled time.
    Text must match exactly; a partial chain never earns savings.
    """
    events = sorted((e for e in events if e.user_id == user_id), key=lambda e: (e.occurred_at, e.id))
    filters = spec["trigger"]["filter"]
    days = []
    if events:
        start = events[0].occurred_at.astimezone(tz)
        first = start.date() + timedelta(days=int(start.strftime("%H:%M") > filters["time"]))
        days = schedule_days(first, last_day(events, tz, filters["time"]), filters["days"])
    wanted = [signature(a) for a in spec["actions"]]
    matched, matched_ids = set(), set()
    for day in days:
        actors = {}
        for event in events:
            local = event.occurred_at.astimezone(tz)
            action = action_from_event(event)
            if local.date() == day and on_time(local, filters["time"]) and action and not event.features.get("source_key"):
                actors.setdefault(event.actor, []).append((event.id, signature(action)))
        for observed in actors.values():
            if [s for _, s in observed] == wanted:
                matched.add(day)
                matched_ids.update(i for i, _ in observed)
                break
    fired = [f"schedule:{d}" for d in days]
    wrong = [f"schedule:{d}" for d in days if d not in matched]
    return {"would_fire": len(fired), "matched": len(matched), "wrong_fires": len(wrong),
            "misses": len(expected - matched_ids),
            "minutes_saved": round(len(matched) * sum(ACTION_MINUTES[a["op"]] for a in spec["actions"]), 2),
            "fired_event_ids": fired, "wrong_fire_event_ids": wrong,
            "missed_event_ids": sorted(expected - matched_ids), "window_minutes": 0}
