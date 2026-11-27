# Repeatless

Find repeated work across Gmail, Google Calendar, and Slack, draft a recipe, and backtest it before approval.

Implementation follows the supplied Repeatless BRD and PRD. The first milestone is deterministic discovery on synthetic history. Real OAuth, GPT drafting, and execution are later milestones.

## Branch workflow

`main` holds reviewed releases. Work happens on `codex/<area>` feature branches; merge through GitHub pull requests. Do not merge feature work locally unless requested.

Planned branches, in dependency order:

1. `codex/event-mining-foundation`: event model, synthetic history, deterministic miner, recipe validation, backtester, evaluation and tests.
2. `codex/api-persistence`: FastAPI endpoints and PostgreSQL persistence.
3. `codex/discovery-ui`: React/Vite feed, evidence and backtest views.
4. `codex/recipe-drafting`: validated OpenAI Structured Outputs.
5. `codex/approval-execution`: approvals, shadow review, idempotent execution, run log and pause switch.
6. `codex/oauth-connectors`: Gmail, Calendar and Slack OAuth and backfill.

Create each new branch from updated `main` after its prerequisite PR merges. If work must begin before that merge, create a stacked branch from its prerequisite and target that branch in the PR; retarget after merging. Keep commits focused and include test results in PR descriptions.

No remote is configured. Add your GitHub repository later and push `main` and the feature branch. Never commit credentials, tokens, or personal activity history.

## Run the first milestone

Python 3.9 or newer is sufficient; this foundation has no third-party dependencies.

```sh
make demo
make test
make eval
python3 -m repeatless demo --json
python3 -m repeatless events > /tmp/repeatless-synthetic-events.json
```

The demo prints ranked patterns, their trigger filters, and historical backtest results. JSON output includes validated recipes and evidence event IDs. All recipes are drafts; this milestone has no executor and makes no network requests.

## Implemented

- Normalized metadata events with user isolation and timezone-aware timestamps.
- Reproducible 30-day synthetic history containing five routines and unrelated activity.
- Numeric/date subject normalization and ordered sequence mining with configurable count, consistency and time-window thresholds.
- Strict recipe and action validation, including Gmail label/archive/forward, Calendar create event and Slack post message.
- Historical replay reporting fires, matches, wrong fires, misses and estimated savings.
- Tests and a CI evaluation gate.

## Evaluation

Run `make eval` to reproduce these results. This evaluates synthetic fixtures, not accuracy on real accounts.

| Metric | Result |
| --- | --- |
| Events | 192 |
| Planted patterns found | 5 of 5 |
| Suggestions | 5 |
| Precision / recall | 100% / 100% |
| Backtests matching fixture ground truth | 5 of 5 |

The invoice pattern fires 12 times, matches 11 historical sequences, and has 1 wrong fire. A structured `not_in` sender condition removes that wrong fire; the tests cover this refinement. Savings use fixed per-action estimates and credit only historical matches. Misses count supplied positive examples skipped by recipe filters or conditions; unknown real-world misses cannot be inferred from this fixture.

## Current boundaries

This branch implements the discovery foundation as a CLI and importable Python modules. API, database, UI, GPT naming/drafting, OAuth, schedule mining and execution are pending on the branches listed above. Names and drafts currently come from deterministic code.

The miner groups complete ordered chains and requires 80% consistency by default. It does not yet mine frequent subsequences inside noisy chains. Where available, action `source_key` metadata associates actions with triggers; other cross-app associations use actor and time proximity and need evaluation on real data. Mining currently scans event pairs and should be indexed before large imports. Numeric and ISO-date templates are supported; personal-name abstraction is pending.

## Module map

- `repeatless/models.py`: normalized events and subject templates.
- `repeatless/seed.py`: synthetic activity and planted ground truth.
- `repeatless/miner.py`: ordered chains, evidence and ranking.
- `repeatless/recipes.py`: recipe schema and action allowlist.
- `repeatless/backtest.py`: historical replay and savings estimates.
- `repeatless/evaluate.py`: reproducible metrics and evaluation gates.

## Built with Codex

Codex established the branch workflow and implemented this foundation, its tests, CLI and CI checks from the supplied BRD/PRD. Verification commands are listed above; subsequent pull requests should record their own scope and results.
