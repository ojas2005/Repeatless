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
