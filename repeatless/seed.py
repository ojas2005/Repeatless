"""Reproducible, entirely synthetic 30-day history and independent labels."""
from datetime import datetime, timedelta, timezone
from .models import Event


def generate_history():
    start = datetime(2026, 10, 28, 8, tzinfo=timezone.utc)
    events, truth = [], []
    scenarios = [
        ("invoice", 12, "vendor.example", "Invoice #{}", [
            {"app": "gmail", "op": "add_label", "label": "Finance/Invoices"},
            {"app": "gmail", "op": "forward", "to": "finance@example.com"}]),
        ("report", 8, "client.example", "Weekly report {}", [
            {"app": "slack", "op": "post_message", "channel": "#client-updates", "text": "New client report received"}]),
        ("meeting", 6, "partner.example", "Meeting request {}", [
            {"app": "calendar", "op": "create_event", "title": "Partner catch-up", "duration_minutes": 30}]),
        ("newsletter", 15, "news.example", "Daily digest {}", [
            {"app": "gmail", "op": "archive"}]),
        ("standup", 20, None, "Daily standup", [
            {"app": "slack", "op": "post_message", "channel": "#team", "text": "Please add your standup notes"}]),
    ]
    for slot, (name, count, domain, subject, actions) in enumerate(scenarios):
        positives, triggers = [], []
        for n in range(count):
            key = f"{name}-{n}"
            at = start + timedelta(days=n, hours=slot * 2)
            app, verb = ("gmail", "message.received") if domain else ("calendar", "event.ended")
            features = {"from_domain": domain, "from_email": "sender@" + domain, "subject": subject.format(4000+n)} if domain else {"calendar_name": "Work", "title": subject}
            events.append(Event(key, "demo", "demo@example.com", app, verb, key, at, features))
            triggers.append(key)
            # One invoice shares the signature but was intentionally left alone.
            if name == "invoice" and n == count - 1:
                events[-1].features["from_email"] = "manager@vendor.example"
                continue
            positives.append(key)
            for step, action in enumerate(actions):
                params = {k: v for k, v in action.items() if k not in ("app", "op")}
                events.append(Event(f"{key}-action-{step}", "demo", "demo@example.com", action["app"], action["op"],
                                    key if action["app"] == app else f"output-{key}-{step}",
                                    at + timedelta(minutes=step + 2), {**params, "source_key": key}))
        truth.append({"name": name, "positive_trigger_ids": positives, "trigger_ids": triggers,
                      "actions": actions, "would_fire": count, "matched": len(positives)})
    # A clock habit: an email to the team lead around 13:30 UTC (19:00 IST) on 18 of the last 20 days.
    habit = {"app": "gmail", "op": "send_email", "to": "lead@example.com", "subject": "Daily update"}
    sent = []
    for day in range(10, 30):
        if day in (15, 22):
            continue
        key = f"daily-update-{day}"
        events.append(Event(key, "demo", "demo@example.com", "gmail", "send_email", key,
                            start + timedelta(days=day, hours=5, minutes=28 + day % 5), {"to": habit["to"], "subject": habit["subject"]}))
        sent.append(key)
    truth.append({"name": "daily_update", "positive_trigger_ids": sent, "trigger_ids": sent, "actions": [habit],
                  "would_fire": 20, "matched": len(sent)})
    for day in range(30):
        for n in range(2):
            key = f"noise-{day}-{n}"
            events.append(Event(key, "demo", "demo@example.com", "gmail", "message.received", key,
                                start + timedelta(days=day, hours=12+n),
                                {"from_domain": f"sender{day}.example", "subject": f"One-off note {day}-{n}"}))
    return sorted(events, key=lambda e: (e.occurred_at, e.id)), truth
