import time
from .backtest import backtest
from datetime import timezone

from .miner import mine, mine_daily, signature
from .seed import generate_history


def evaluate():
    started = time.perf_counter()
    events, truth = generate_history()
    patterns = mine(events) + mine_daily(events, timezone.utc)
    found, accurate = set(), 0
    rows = []
    for pattern in patterns:
        label = next((t for t in truth if set(pattern.trigger_event_ids) == set(t["trigger_ids"])
                      and signature(pattern.recipe["actions"]) == signature(t["actions"])), None)
        expected = label["positive_trigger_ids"] if label else []
        result = backtest(pattern.recipe, events, pattern.user_id, expected, tz=timezone.utc)
        if label:
            found.add(label["name"])
            accurate += int(result["would_fire"] == label["would_fire"] and result["matched"] == label["matched"]
                            and result["wrong_fires"] == label["would_fire"] - label["matched"] and result["misses"] == 0)
        rows.append({"pattern": label["name"] if label else pattern.id, **result})
    return {"events": len(events), "planted": len(truth), "found": len(found),
            "suggestions": len(patterns), "recall": len(found) / len(truth),
            "precision": len(found) / len(patterns) if patterns else 0,
            "backtest_accuracy": accurate / len(truth),
            "elapsed_ms": round((time.perf_counter() - started) * 1000, 2), "backtests": rows}
