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


class ScheduleTests(ApiFixture):
    def setUp(self):
        super().setUp()
        with self.engine.begin() as conn:
            connectors.save_token(conn, "gmail", {"access_token": "test", "refresh_token": "test", "expires_at": 9e12})

    def create(self, time="19:00"):
        return self.client.post("/api/schedules", json={"to": "Friend@Example.com", "time": time, "timezone": "Asia/Kolkata"})

    def test_sends_once_per_day_at_local_time_and_respects_pause(self):
        from repeatless import schedules
        schedule = self.create().json()
        self.assertEqual(schedule["to"], "friend@example.com")
        before = datetime(2030, 1, 10, 13, 29, tzinfo=timezone.utc)  # 18:59 IST, after any real creation date
        at = datetime(2030, 1, 10, 13, 30, tzinfo=timezone.utc)  # 19:00 IST
        with mock.patch.object(connectors, "send_email") as send:
            self.assertEqual(schedules.run_due(self.engine, before), [])
            runs = schedules.run_due(self.engine, at)
            schedules.run_due(self.engine, at + timedelta(hours=2))  # Same local day: no second email.
        self.assertEqual((send.call_count, runs[0]["status"]), (1, "completed"))
        self.assertEqual(send.call_args.args[1], "friend@example.com")
        self.client.patch("/api/workspace", json={"paused": True})
        with mock.patch.object(connectors, "send_email") as send:
            schedules.run_due(self.engine, at + timedelta(days=1))
        send.assert_not_called()
        self.client.patch("/api/workspace", json={"paused": False})
        with mock.patch.object(connectors, "send_email", side_effect=RuntimeError("quota")):
            failed = schedules.run_due(self.engine, at + timedelta(days=2))
        self.assertEqual(failed[0]["status"], "failed")
        self.assertIn("quota", failed[0]["result"])

    def test_validation_and_gmail_required(self):
        bad = self.client.post("/api/schedules", json={"to": "not-an-email", "time": "19:00", "timezone": "Asia/Kolkata"})
        self.assertEqual(bad.status_code, 422)
        self.assertEqual(self.create(time="25:00").status_code, 422)
        with self.engine.begin() as conn:
            conn.execute(__import__("repeatless.database", fromlist=["credentials"]).credentials.delete())
        self.assertEqual(self.create().status_code, 409)
