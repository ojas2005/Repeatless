from .miner import following_actions, signature
from .recipes import ACTION_MINUTES, matches, validate_recipe


def backtest(spec, events, user_id, expected_trigger_ids=(), window_minutes=30):
    """Misses are known positive examples skipped by the trigger/conditions.

    Wrong fires include incomplete or different historical action sequences.
    Savings credit only matched history; they are estimates, not measured time.
    """
    validate_recipe(spec)
    if window_minutes <= 0:
        raise ValueError("Invalid backtest window")
    events = [e for e in events if e.user_id == user_id]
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
