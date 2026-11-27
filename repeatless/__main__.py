import argparse
import json
from .backtest import backtest
from .evaluate import evaluate
from .miner import mine
from .seed import generate_history


def main():
    parser = argparse.ArgumentParser(description="Repeatless synthetic discovery demo; no external actions")
    parser.add_argument("command", choices=("demo", "eval", "events"), nargs="?", default="demo")
    parser.add_argument("--json", action="store_true", help="Print machine-readable JSON")
    args = parser.parse_args()
    events, _ = generate_history()
    if args.command == "events":
        print(json.dumps([e.to_dict() for e in events], indent=2))
    elif args.command == "eval":
        result = evaluate()
        if args.json:
            print(json.dumps(result, indent=2))
        else:
            print("Synthetic dataset evaluation")
            for key in ("events", "found", "planted", "suggestions", "recall", "precision", "backtest_accuracy", "elapsed_ms"):
                print(f"{key}: {result[key]}")
        if result["recall"] < 1 or result["precision"] < 0.8 or result["backtest_accuracy"] < 1:
            raise SystemExit(1)
    else:
        result = [{**p.to_dict(), "draft_source": "deterministic", "status": "draft",
                   "backtest": backtest(p.recipe, events, p.user_id, [row[0] for row in p.evidence])} for p in mine(events)]
        if args.json:
            print(json.dumps(result, indent=2))
        else:
            print("REPEATLESS · Synthetic history · Drafts only\n")
            for pattern in result:
                test = pattern["backtest"]
                print(f"{pattern['id']}  {pattern['name']}")
                print(f"  {pattern['support_count']} repetitions · {test['would_fire']} fires · {test['wrong_fires']} wrong · {test['minutes_saved']} estimated minutes")
                print(f"  Filter: {pattern['recipe']['trigger']['filter']}\n")


if __name__ == "__main__":
    main()
