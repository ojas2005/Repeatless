import copy
import unittest
from dataclasses import replace
from datetime import timedelta

from repeatless.backtest import backtest
from repeatless.evaluate import evaluate
from repeatless.miner import mine
from repeatless.models import subject_template
from repeatless.recipes import validate_recipe
from repeatless.seed import generate_history


class FoundationTests(unittest.TestCase):
    def setUp(self):
        self.events, self.truth = generate_history()
        self.patterns = mine(self.events)
        self.invoice = next(p for p in self.patterns if p.recipe["trigger"]["filter"].get("from_domain") == "vendor.example")

    def test_seed_evaluation_meets_targets(self):
        result = evaluate()
        self.assertEqual((result["found"], result["planted"]), (6, 6))
        self.assertEqual(result["precision"], 1)
        self.assertEqual(result["backtest_accuracy"], 1)

    def test_subject_variants_normalize(self):
        self.assertEqual(subject_template("Invoice #123 on 2026-11-01"), "invoice #{n} on {date}")

    def test_wrong_fire_and_refinement(self):
        expected = next(t["positive_trigger_ids"] for t in self.truth if t["name"] == "invoice")
        original = backtest(self.invoice.recipe, self.events, "demo", expected)
        self.assertEqual((original["would_fire"], original["matched"], original["wrong_fires"]), (12, 11, 1))
        refined = copy.deepcopy(self.invoice.recipe)
        refined["conditions"] = [{"field": "from_email", "op": "not_in", "value": ["manager@vendor.example"]}]
        result = backtest(refined, self.events, "demo", expected)
        self.assertEqual((result["would_fire"], result["wrong_fires"], result["misses"]), (11, 0, 0))

    def test_filtering_positive_history_reports_misses(self):
        spec = copy.deepcopy(self.invoice.recipe)
        spec["conditions"] = [{"field": "from_email", "op": "not_in", "value": ["sender@vendor.example"]}]
        self.assertEqual(backtest(spec, self.events, "demo", [row[0] for row in self.invoice.evidence])["misses"], 11)

    def test_user_isolation_and_input_order(self):
        other = [replace(e, id="other-" + e.id, user_id="other") for e in self.events]
        patterns = mine(list(reversed(self.events + other)))
        self.assertEqual(len(patterns), 10)
        self.assertTrue(all(p.support_count <= 20 for p in patterns))
        self.assertEqual(backtest(self.invoice.recipe, self.events + other, "demo")["would_fire"], 12)

    def test_outside_time_window_does_not_count(self):
        delayed = [replace(e, occurred_at=e.occurred_at + timedelta(minutes=40))
                   if e.id.startswith("invoice-") and "action" in e.id else e for e in self.events]
        self.assertFalse(any(p.recipe["trigger"]["filter"].get("from_domain") == "vendor.example" for p in mine(delayed)))

    def test_action_order_matters(self):
        spec = copy.deepcopy(self.invoice.recipe)
        spec["actions"].reverse()
        self.assertEqual(backtest(spec, self.events, "demo")["matched"], 0)

    def test_minimum_support(self):
        self.assertEqual(mine(self.events, min_count=21), [])

    def test_validator_rejects_unknown_and_malformed_actions(self):
        for action in ({"app": "gmail", "op": "delete"}, {"app": "slack", "op": "post_message", "channel": "#a"},
                       {"app": "calendar", "op": "create_event", "title": "x", "duration_minutes": True},
                       {"app": "gmail", "op": "forward", "to": "invalid"}):
            spec = copy.deepcopy(self.invoice.recipe)
            spec["actions"] = [action]
            with self.assertRaises(ValueError):
                validate_recipe(spec)

    def test_validator_rejects_extra_fields(self):
        spec = copy.deepcopy(self.invoice.recipe)
        spec["approved"] = True
        with self.assertRaises(ValueError):
            validate_recipe(spec)

    def test_validator_handles_malformed_condition(self):
        spec = copy.deepcopy(self.invoice.recipe)
        spec["conditions"] = [{"field": [], "op": "in", "value": ["x"]}]
        with self.assertRaises(ValueError):
            validate_recipe(spec)

    def test_different_actions_are_not_combined_into_an_invented_chain(self):
        altered = [e for e in self.events if not (e.id.startswith("invoice-") and "action" in e.id
                   and ((int(e.id.split("-")[1]) % 2 == 0 and e.verb == "forward")
                        or (int(e.id.split("-")[1]) % 2 == 1 and e.verb == "add_label")))]
        self.assertFalse(any(p.recipe["trigger"]["filter"].get("from_domain") == "vendor.example" for p in mine(altered)))

    def test_event_requires_timezone_and_rejects_body(self):
        with self.assertRaises(ValueError):
            replace(self.events[0], occurred_at=self.events[0].occurred_at.replace(tzinfo=None))
        with self.assertRaises(ValueError):
            replace(self.events[0], features={"body": "private"})


if __name__ == "__main__":
    unittest.main()
