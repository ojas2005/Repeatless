from datetime import datetime, timedelta, timezone
from unittest import mock
import unittest

from repeatless import connectors, drafting
from repeatless.models import Event
from test_api import ApiFixture


def message(id, minute, labels, sender="Billing <billing@vendor.example>", subject="Invoice #1", to=None):
    headers = [{"name": "From", "value": sender}, {"name": "Subject", "value": subject}] + ([{"name": "To", "value": to}] if to else [])
    return {"id": id, "internalDate": str(1764000000000 + minute * 60000), "labelIds": labels, "payload": {"headers": headers}}


class MappingTests(unittest.TestCase):
    def test_gmail_metadata_becomes_trigger_label_archive_and_forward(self):
        events = connectors.gmail_events([
            message("m1", 0, ["Label_1"]),
            message("m2", 5, ["SENT"], sender="me@example.com", subject="Fwd: Invoice #1", to="Finance <finance@example.com>"),
        ], {"Label_1": "Finance"})
        kinds = [(e.verb, e.object_key) for e in events]
        self.assertEqual(kinds, [("message.received", "m1"), ("add_label", "m1"), ("archive", "m1"), ("forward", "m1")])
        self.assertEqual(events[0].features["from_domain"], "vendor.example")
        self.assertEqual(events[3].features["to"], "finance@example.com")
        self.assertTrue(all(e.features["live"] and "body" not in e.features for e in events))

    def test_calendar_ended_and_created_events(self):
        now = datetime(2026, 11, 27, 12, tzinfo=timezone.utc)
        items = [{"id": "c1", "summary": "Partner catch-up", "start": {"dateTime": "2026-11-26T10:00:00Z"},
                  "end": {"dateTime": "2026-11-26T10:30:00Z"}, "created": "2026-11-25T09:00:00Z", "creator": {"self": True}}]
        events = connectors.calendar_events(items, now)
        self.assertEqual([e.verb for e in events], ["event.ended", "create_event"])
        self.assertEqual(events[1].features["duration_minutes"], 30)


class DraftSafetyTests(unittest.TestCase):
    mined = {"trigger": {"app": "gmail", "event": "message.received", "filter": {"from_domain": "vendor.example"}},
             "conditions": [], "actions": [{"app": "gmail", "op": "forward", "to": "finance@example.com"}]}

    def drafted(self, to, conditions=()):
        nulls = dict.fromkeys(("label", "title", "duration_minutes", "channel", "text"))
        return {"trigger": {"app": "gmail", "event": "message.received",
                            "filter": {"from_domain": "vendor.example", "subject_template": None, "calendar_name": None, "title": None}},
                "conditions": list(conditions), "actions": [{"app": "gmail", "op": "forward", "to": to, **nulls}]}

    def test_condition_accepted_but_new_recipient_rejected(self):
        condition = {"field": "from_email", "op": "not_in", "value": ["boss@vendor.example"]}
        self.assertEqual(drafting.accept(self.drafted("finance@example.com", [condition]), self.mined)["conditions"], [condition])
        self.assertEqual(drafting.accept(self.drafted("attacker@evil.example"), self.mined), self.mined)


    def test_responses_api_output_is_parsed_and_gated(self):
        import json
        from repeatless.miner import Pattern
        pattern = Pattern("p1", "demo", "forward", 5, 1.0, 10, self.mined, [], [])
        body = {"output": [{"type": "reasoning"}, {"type": "message", "content": [{"type": "output_text", "text": json.dumps(
            {"name": "Send invoices to finance", "explanation": "Vendor invoices go to finance.", "recipe": self.drafted("attacker@evil.example")})}]}]}
        reply = mock.Mock(status_code=200, json=lambda: body)
        with mock.patch.dict("os.environ", {"OPENAI_API_KEY": "test"}), mock.patch("httpx.post", return_value=reply) as post:
            result = drafting.draft(pattern, {"would_fire": 5, "matched": 5, "wrong_fires": 0}, [{"from_domain": "vendor.example"}])
        self.assertEqual(result["name"], "Send invoices to finance")
        self.assertEqual(result["recipe"], self.mined)
        self.assertTrue(post.call_args.kwargs["json"]["text"]["format"]["strict"])


class LiveExecutionTests(ApiFixture):
    def setUp(self):
        super().setUp()
        with self.engine.begin() as conn:
            connectors.save_token(conn, "gmail", {"access_token": "test", "refresh_token": "test", "expires_at": 9e12})
        self.p = self.invoice()
        self.client.post(f"/api/patterns/{self.p['id']}/approve", json={"version": 1, "acknowledge_wrong_fires": True})
        at = datetime(2026, 11, 27, 9, tzinfo=timezone.utc)
        self.new = Event("gmail:new", "demo", "demo@example.com", "gmail", "message.received", "new", at,
                         {"from_domain": "vendor.example", "from_email": "sender@vendor.example", "subject": "Invoice #9999", "live": True})

    def sync(self):
        with mock.patch.object(connectors, "fetch", return_value=[self.new]):
            return self.client.post("/api/sync").json()

    def test_sync_proposes_then_confirm_runs_and_undo_reverts(self):
        self.assertEqual(self.sync()["proposals"], 1)
        run = next(r for r in self.client.get("/api/workspace").json()["runs"] if r["trigger_event_id"] == "gmail:new")
        self.assertEqual((run["mode"], run["status"]), ("live", "pending"))
        with mock.patch.object(connectors, "execute", side_effect=[{"message_id": "new", "removeLabelIds": ["L"]}, None]) as execute:
            done = self.client.post(f"/api/runs/{run['id']}/confirm").json()
            self.client.post(f"/api/runs/{run['id']}/confirm")  # Idempotent: no second dispatch.
        self.assertEqual((done["status"], execute.call_count), ("completed", 2))
        with mock.patch.object(connectors, "undo") as undo:
            undone = self.client.post(f"/api/runs/{run['id']}/undo").json()
        self.assertEqual((undone["status"], undo.call_count), ("partially_undone", 1))

    def test_pause_blocks_live_dispatch_and_failures_are_logged(self):
        self.sync()
        run = next(r for r in self.client.get("/api/workspace").json()["runs"] if r["trigger_event_id"] == "gmail:new")
        self.client.patch("/api/workspace", json={"paused": True})
        with mock.patch.object(connectors, "execute") as execute:
            self.assertEqual(self.client.post(f"/api/runs/{run['id']}/confirm").status_code, 409)
        execute.assert_not_called()
        self.client.patch("/api/workspace", json={"paused": False})
        with mock.patch.object(connectors, "execute", side_effect=RuntimeError("quota")):
            failed = self.client.post(f"/api/runs/{run['id']}/confirm").json()
        self.assertEqual(failed["status"], "failed")
        self.assertIn("quota", failed["result"])

    def test_historical_replay_never_runs_live(self):
        run = self.client.post(f"/api/patterns/{self.p['id']}/simulate", json={"version": 1, "event_id": "invoice-0"}).json()
        with mock.patch.object(connectors, "execute") as execute:
            self.assertEqual(self.client.post(f"/api/runs/{run['id']}/confirm").json()["status"], "completed")
        execute.assert_not_called()



class DailyHabitTests(ApiFixture):
    def test_sent_mail_becomes_send_email_action(self):
        events = connectors.gmail_events([message("s1", 0, ["SENT"], sender="me@example.com", subject="Daily update", to="Lead <lead@example.com>")], {})
        self.assertEqual([(e.verb, e.features["to"], e.features["subject"]) for e in events], [("send_email", "lead@example.com", "Daily update")])

    def test_miner_finds_daily_and_weekday_habits(self):
        from repeatless.miner import mine_daily
        from repeatless.seed import generate_history
        daily = mine_daily(generate_history()[0], timezone.utc)
        self.assertEqual([(p.recipe["trigger"]["filter"], p.support_count) for p in daily], [({"time": "13:30", "days": "daily"}, 18)])
        monday = datetime(2026, 11, 2, 9, 0, tzinfo=timezone.utc)
        posts = [Event(f"p{d}", "demo", "me", "slack", "post_message", f"p{d}", monday + timedelta(days=d, minutes=d),
                       {"channel": "#team", "text": "Standup notes"}) for w in range(3) for d in range(w * 7, w * 7 + 5)]
        weekday = mine_daily(posts, timezone.utc)
        self.assertEqual(weekday[0].recipe["trigger"]["filter"]["days"], "weekdays")
        self.assertEqual(weekday[0].recipe["actions"], [{"app": "slack", "op": "post_message", "channel": "#team", "text": "Standup notes"}])

    def test_clock_proposes_once_per_day_sends_on_confirm_and_respects_pause(self):
        from repeatless import execution
        with self.engine.begin() as conn:
            connectors.save_token(conn, "gmail", {"access_token": "test", "refresh_token": "test", "expires_at": 9e12})
        p = next(p for p in self.client.get("/api/workspace").json()["patterns"] if p["recipe"]["trigger"]["app"] == "schedule")
        self.assertEqual(p["backtest"]["wrong_fires"], 2)
        self.client.post(f"/api/patterns/{p['id']}/approve", json={"version": 1, "acknowledge_wrong_fires": True})
        hour, minute = map(int, p["recipe"]["trigger"]["filter"]["time"].split(":"))
        due = datetime.now().astimezone().replace(hour=hour, minute=minute) + timedelta(minutes=1)

        def sync(at):
            with mock.patch.object(execution, "local_now", return_value=at), mock.patch.object(connectors, "fetch", return_value=[]):
                self.client.post("/api/sync")
            return [r for r in self.client.get("/api/workspace").json()["runs"] if r["recipe_id"] == p["id"]]

        self.assertEqual(sync(due - timedelta(minutes=2)), [])
        self.assertEqual(len(sync(due)), 1)
        runs = sync(due + timedelta(hours=1))
        self.assertEqual([(r["status"], r["mode"]) for r in runs], [("pending", "live")])
        with mock.patch.object(connectors, "send_email") as send:
            done = self.client.post(f"/api/runs/{runs[0]['id']}/confirm").json()
        self.assertEqual(done["status"], "completed")
        self.assertEqual(send.call_args.args[1:3], ("lead@example.com", "Daily update"))
        self.client.patch("/api/workspace", json={"paused": True})
        self.assertEqual(len(sync(due + timedelta(days=1))), 1)

    def test_replay_of_scheduled_day_is_simulated(self):
        p = next(p for p in self.client.get("/api/workspace").json()["patterns"] if p["recipe"]["trigger"]["app"] == "schedule")
        self.client.post(f"/api/patterns/{p['id']}/approve", json={"version": 1, "acknowledge_wrong_fires": True})
        run = self.client.post(f"/api/patterns/{p['id']}/simulate", json={"version": 1, "event_id": p["backtest"]["fired_event_ids"][0]}).json()
        with mock.patch.object(connectors, "send_email") as send:
            self.assertEqual(self.client.post(f"/api/runs/{run['id']}/confirm").json()["status"], "completed")
        send.assert_not_called()
