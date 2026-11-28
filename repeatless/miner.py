from collections import defaultdict
from dataclasses import dataclass
from datetime import timedelta
import hashlib
import json

from .recipes import ACTION_FIELDS, ACTION_MINUTES, TRIGGERS, validate_recipe


def action_from_event(event):
    fields = ACTION_FIELDS.get((event.app, event.verb))
    if fields is None or not fields <= event.features.keys():
        return None
    return {"app": event.app, "op": event.verb, **{k: event.features[k] for k in fields}}


def signature(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def following_actions(trigger, events, window_minutes=30):
    result = []
    for event in events:
        delta = event.occurred_at - trigger.occurred_at
        if event.user_id != trigger.user_id or event.actor != trigger.actor or not timedelta(0) < delta <= timedelta(minutes=window_minutes):
            continue
        source = event.features.get("source_key")
        if source is not None and source != trigger.object_key:
            continue
        if event.app == trigger.app and source is None and event.object_key != trigger.object_key:
            continue
        action = action_from_event(event)
        if action:
            result.append((event, action))
    return sorted(result, key=lambda pair: (pair[0].occurred_at, pair[0].id))


@dataclass
class Pattern:
    id: str
    user_id: str
    name: str
    support_count: int
    consistency: float
    score: float
    recipe: dict
    evidence: list
    trigger_event_ids: list

    def to_dict(self):
        return self.__dict__


def mine(events, min_count=3, min_consistency=0.8, window_minutes=30):
    if min_count < 1 or not 0 < min_consistency <= 1 or window_minutes <= 0:
        raise ValueError("Invalid mining thresholds")
    groups = defaultdict(list)
    for event in sorted(events, key=lambda e: (e.occurred_at, e.id)):
        if (event.app, event.verb) not in TRIGGERS:
            continue
        fields = ("from_domain", "subject_template") if event.app == "gmail" else ("calendar_name", "title")
        filters = {key: event.field(key) for key in fields if event.field(key)}
        if filters:
            trigger = {"app": event.app, "event": event.verb, "filter": filters}
            groups[(event.user_id, signature(trigger))].append(event)
    patterns = []
    for (user_id, trigger_json), triggers in groups.items():
        # Count whole ordered chains; never assemble actions that were only
        # observed separately into an invented sequence.
        chains = defaultdict(list)
        for trigger in triggers:
            following = following_actions(trigger, events, window_minutes)
            if following:
                chain = [action for _, action in following]
                chains[signature(chain)].append([trigger.id] + [e.id for e, _ in following])
        for chain_json, evidence in chains.items():
            support = len(evidence)
            consistency = support / len(triggers)
            if support < min_count or consistency < min_consistency:
                continue
            actions = json.loads(chain_json)
            spec = {"trigger": json.loads(trigger_json), "conditions": [], "actions": actions}
            validate_recipe(spec)
            pattern_id = hashlib.sha256((user_id + trigger_json + chain_json).encode()).hexdigest()[:12]
            name = " → ".join(action["op"].replace("_", " ") for action in actions)
            minutes = sum(ACTION_MINUTES[a["op"]] for a in actions)
            patterns.append(Pattern(pattern_id, user_id, name, support, consistency,
                                    round(support * consistency * minutes, 2), spec,
                                    evidence, [e.id for e in triggers]))
    return sorted(patterns, key=lambda p: (-p.score, p.id))


# Daily habits -----------------------------------------------------------
# An action you take at about the same local time on most days becomes a
# recipe fired by the clock instead of by another event.

HABIT_FIELDS = {"send_email": ("to",), "post_message": ("channel",), "create_event": ("title", "duration_minutes")}
HABIT_WINDOW = 45  # Minutes either side of the usual time that still count as the habit.


def habit_key(action):
    return signature({k: action[k] for k in ("app", "op", *HABIT_FIELDS[action["op"]])})


def daily_actions(events, tz):
    """First occurrence per (habit, local day) of every habit-shaped action."""
    days = defaultdict(dict)
    for event in sorted(events, key=lambda e: (e.occurred_at, e.id)):
        action = action_from_event(event)
        if action and action["op"] in HABIT_FIELDS and event.features.get("source_key") is None:  # Not a reaction to another event.
            local = event.occurred_at.astimezone(tz)
            days[(event.user_id, habit_key(action))].setdefault(local.date(), (local, event, action))
    return days


def schedule_days(first, last, rule):
    day, out = first, []
    while day <= last:
        if rule == "daily" or day.weekday() < 5:
            out.append(day)
        day += timedelta(days=1)
    return out


def last_day(events, tz, time):
    """The last day whose scheduled time is already inside the history."""
    end = max((e.occurred_at.astimezone(tz) for e in events), default=None)
    if end is None:
        return None
    return end.date() if end.strftime("%H:%M") >= time else end.date() - timedelta(days=1)


def on_time(local, time):
    hour, minute = map(int, time.split(":"))
    return abs(local.hour * 60 + local.minute - hour * 60 - minute) <= HABIT_WINDOW


def mine_daily(events, tz, min_days=3, min_consistency=0.6):
    patterns = []
    for (user_id, key), seen in daily_actions(events, tz).items():
        if len(seen) < min_days:
            continue
        minutes = sorted(l.hour * 60 + l.minute for l, _, _ in seen.values())
        usual = round(minutes[len(minutes) // 2] / 5) * 5 % 1440
        time = f"{usual // 60:02d}:{usual % 60:02d}"
        hits = {d: v for d, v in seen.items() if on_time(v[0], time)}
        rule = "weekdays" if all(d.weekday() < 5 for d in hits) else "daily"
        expected = schedule_days(min(hits), last_day(events, tz, time), rule) if hits else []
        if len(hits) < min_days or not expected or len(hits) / len(expected) < min_consistency:
            continue
        latest = hits[max(hits)][2]  # Free text such as subject or message comes from the most recent day.
        spec = {"trigger": {"app": "schedule", "event": "daily", "filter": {"time": time, "days": rule}},
                "conditions": [], "actions": [latest]}
        validate_recipe(spec)
        evidence = [[hits[d][1].id] for d in sorted(hits)]
        consistency = len(hits) / len(expected)
        label = {"send_email": f"email {latest.get('to')}", "post_message": f"post in {latest.get('channel')}",
                 "create_event": f"create “{latest.get('title')}”"}[latest["op"]]
        patterns.append(Pattern(hashlib.sha256((user_id + "daily" + key + time + rule).encode()).hexdigest()[:12], user_id,
                                f"{label} {'every weekday' if rule == 'weekdays' else 'every day'} at {time}",
                                len(hits), round(consistency, 3), round(len(hits) * consistency * ACTION_MINUTES[latest["op"]], 2),
                                spec, evidence, [row[0] for row in evidence]))
    return sorted(patterns, key=lambda p: (-p.score, p.id))
