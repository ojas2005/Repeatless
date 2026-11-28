"""Strict action allowlist. Validation never grants execution permission."""
from typing import Any, Dict
import re

ACTION_FIELDS = {
    ("gmail", "add_label"): {"label"},
    ("gmail", "archive"): set(),
    ("gmail", "forward"): {"to"},
    ("gmail", "send_email"): {"to", "subject"},
    ("calendar", "create_event"): {"title", "duration_minutes"},
    ("slack", "post_message"): {"channel", "text"},
}
TRIGGERS = {("gmail", "message.received"), ("calendar", "event.ended"), ("schedule", "daily")}
SCHEDULE_DAYS = ("daily", "weekdays")
FILTER_FIELDS = {"from_domain", "subject_template", "calendar_name", "title"}
CONDITION_FIELDS = FILTER_FIELDS | {"from_email"}
ACTION_MINUTES = {"add_label": 0.5, "archive": 0.5, "forward": 2, "send_email": 2, "create_event": 4, "post_message": 2}


def exact_keys(value, keys, context):
    if not isinstance(value, dict) or set(value) != set(keys):
        raise ValueError("Invalid fields in " + context)


def validate_recipe(spec: Dict[str, Any]) -> Dict[str, Any]:
    exact_keys(spec, {"trigger", "conditions", "actions"}, "recipe")
    trigger = spec["trigger"]
    exact_keys(trigger, {"app", "event", "filter"}, "trigger")
    if not isinstance(trigger["app"], str) or not isinstance(trigger["event"], str):
        raise ValueError("Invalid trigger")
    if (trigger["app"], trigger["event"]) not in TRIGGERS:
        raise ValueError("Unsupported trigger")
    filters = trigger["filter"]
    if trigger["app"] == "schedule":
        exact_keys(filters, {"time", "days"}, "schedule")
        if not isinstance(filters["time"], str) or not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", filters["time"]) or filters["days"] not in SCHEDULE_DAYS:
            raise ValueError("Invalid schedule")
    elif not isinstance(filters, dict) or not filters or set(filters) - FILTER_FIELDS:
        raise ValueError("A supported metadata filter is required")
    if any(not isinstance(v, str) or not v.strip() for v in filters.values()):
        raise ValueError("Filters must be nonempty strings")
    conditions = spec["conditions"]
    if not isinstance(conditions, list) or len(conditions) > 20:
        raise ValueError("Invalid conditions")
    for condition in conditions:
        exact_keys(condition, {"field", "op", "value"}, "condition")
        if not isinstance(condition["field"], str) or not isinstance(condition["op"], str):
            raise ValueError("Invalid condition field or operator")
        if condition["field"] not in CONDITION_FIELDS or condition["op"] not in ("in", "not_in"):
            raise ValueError("Unsupported condition")
        if not isinstance(condition["value"], list) or not condition["value"] or any(not isinstance(v, str) for v in condition["value"]):
            raise ValueError("Conditions require a nonempty list of strings")
    actions = spec["actions"]
    if not isinstance(actions, list) or not 1 <= len(actions) <= 10:
        raise ValueError("A recipe requires 1 to 10 actions")
    for action in actions:
        if not isinstance(action, dict) or not isinstance(action.get("app"), str) or not isinstance(action.get("op"), str):
            raise ValueError("Invalid action")
        fields = ACTION_FIELDS.get((action["app"], action["op"]))
        if fields is None:
            raise ValueError("Action is outside the allowlist")
        exact_keys(action, {"app", "op"} | fields, "action")
        for key in fields:
            value = action[key]
            if key == "duration_minutes":
                if type(value) is not int or not 1 <= value <= 1440:
                    raise ValueError("Invalid event duration")
            elif not isinstance(value, str) or not value.strip() or len(value) > 2000:
                raise ValueError("Invalid action parameter")
        if action["op"] in ("forward", "send_email") and ("@" not in action["to"] or any(c.isspace() for c in action["to"])):
            raise ValueError("Invalid forwarding address")
    return spec


def matches(event, spec):
    trigger = spec["trigger"]
    if (event.app, event.verb) != (trigger["app"], trigger["event"]):
        return False
    if any(event.field(k) != v for k, v in trigger["filter"].items()):
        return False
    for condition in spec["conditions"]:
        included = event.field(condition["field"]) in condition["value"]
        if included != (condition["op"] == "in"):
            return False
    return True
