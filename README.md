# Repeatless

Find repeated work across Gmail, Google Calendar, and Slack, draft a recipe, and backtest it before approval.

Implementation follows the supplied Repeatless BRD and PRD. The current build is a working local web demo: discover patterns, inspect evidence, edit sender exclusions, backtest, approve shadow mode, replay historical events, confirm simulations and undo reversible simulated actions. Real OAuth, GPT drafting and external execution are not connected yet.

![Repeatless discovery screen](docs/app-preview.jpg)

## Run the web app

Prerequisites: Python 3.9+ and Node 20.19+ (Node 24 tested).

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements.lock
npm --prefix frontend ci
npm --prefix frontend run build
make serve
```

Open **http://127.0.0.1:8000**. FastAPI serves the built React app and API from the same origin. The first startup imports 192 synthetic events automatically. SQLite saves demo edits and run history in ignored `.local/repeatless.db`. Restarting preserves your work.

For frontend development, run `make serve` and `npm --prefix frontend run dev` in separate terminals, then use the Vite URL. Vite proxies `/api` to port 8000. After rebuilding frontend assets, reload the browser; restart the API after Python changes.

Optional Docker Compose setup with PostgreSQL:

```sh
docker compose up --build
```

Compose binds the app to localhost and keeps PostgreSQL inside its network. Its fixed password is for this local demo only. The Compose configuration is validated; the container build and PostgreSQL runtime have not been exercised in this workspace. The verified local path uses SQLite. This is a single-user development workspace with no authentication; do not expose it publicly.

## Try the complete demo

1. Open **Keep invoices moving** from Discover.
2. Review the backtest: 12 fires, 11 matches, 1 wrong fire. Open Evidence to inspect it.
3. Enter `manager@vendor.example` under **Skip these senders**, then select **Save & backtest**. Wrong fires drop to zero and the recipe version increases.
4. Choose **Review & approve**, then explicitly approve shadow mode.
5. Select **Replay a historical event**. Review its proposal in Run history and confirm the simulation.
6. Undo the reversible action. The log explains that forwarding cannot be recalled.
7. Try **Pause all**. It blocks both new proposals and pending confirmations.

Connections allows deleting an app's synthetic events and dependent recipes/runs, then restoring its demo history. Real accounts are never accessed.

## Branch workflow

`main` holds reviewed releases. Work happens on `codex/<area>` feature branches; merge through GitHub pull requests. Do not merge feature work locally unless requested.

Current stacked branches and their PR bases:

| Branch | PR base | Delivered scope |
| --- | --- | --- |
| `codex/event-mining-foundation` | `main` | Events, miner, validation, backtesting, fixtures and eval |
| `codex/api-persistence` | `codex/event-mining-foundation` | FastAPI, SQLAlchemy storage, edits, deletion and restore |
| `codex/approval-execution` | `codex/api-persistence` | Shadow approval, idempotent simulation, run history, undo and pause |
| `codex/discovery-ui` | `codex/approval-execution` | React/Vite web app, packaging, responsive UI and end-to-end verification |

The checked-out UI branch contains the complete demo through its parent branches. Execution simulation was built before the UI so the UI could exercise the full approval flow. Nothing has been merged into `main` or pushed.

Next feature branches: `codex/recipe-drafting` for validated OpenAI Structured Outputs and `codex/oauth-connectors` for real OAuth/backfill. Live execution needs real connector adapters, encrypted token storage, a job queue and retries before enabling it.

Create each new branch from updated `main` after its prerequisite PR merges. If work must begin before that merge, create a stacked branch from its prerequisite and target that branch in the PR; retarget after merging. Keep commits focused and include test results in PR descriptions.

No remote is configured. Add your GitHub repository later and push `main` and the feature branch. Never commit credentials, tokens, or personal activity history.

## CLI and checks

The discovery CLI uses only Python's standard library. The complete test suite also uses the dependencies installed above.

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
- FastAPI endpoints, persisted recipe versions and run history, SQLite local storage and a PostgreSQL-compatible SQLAlchemy schema.
- React/Vite discovery, evidence, backtest, recipe, automations, connections and run-history screens.
- Approval-gated shadow simulation with explicit per-run confirmation, idempotency and pause controls.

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

This is a synthetic-data demo. Names and drafts come from deterministic code. Sender exclusions use a structured form; natural-language editing, GPT drafting, OAuth, real backfill, schedule mining, push subscriptions and live external execution remain pending. Historical replay simulates actions and never sends mail, posts messages or changes calendars. There is no Redis worker, retry queue or dead-letter queue yet. The API supports one demo workspace; authentication, migrations, multi-user authorization and production concurrency hardening are still needed.

Approval is bound to a recipe version. Editing resets the recipe to draft, and pending runs from an older version cannot be confirmed. Replaying the same event for the same version returns the same run. Simulated undo reverses supported operations but marks forwarding as irreversible. The UI never counts simulated actions as actual saved time.

The miner groups complete ordered chains and requires 80% consistency by default. It does not yet mine frequent subsequences inside noisy chains. Where available, action `source_key` metadata associates actions with triggers; other cross-app associations use actor and time proximity and need evaluation on real data. Mining currently scans event pairs and should be indexed before large imports. Numeric and ISO-date templates are supported; personal-name abstraction is pending.

## Module map

- `repeatless/models.py`: normalized events and subject templates.
- `repeatless/seed.py`: synthetic activity and planted ground truth.
- `repeatless/miner.py`: ordered chains, evidence and ranking.
- `repeatless/recipes.py`: recipe schema and action allowlist.
- `repeatless/backtest.py`: historical replay and savings estimates.
- `repeatless/evaluate.py`: reproducible metrics and evaluation gates.
- `repeatless/database.py`: persistence tables and configurable database engine.
- `repeatless/api.py`: workspace, evidence, edits and connection data APIs.
- `repeatless/execution.py`: approval and local simulation lifecycle.
- `frontend/src/App.jsx`: interactive app screens and review flows.
- `frontend/src/styles.css`: responsive styling.

## Verification

- 21 tests pass across mining, validation, backtesting, persistence and approval/simulation safeguards.
- The seeded eval finds all 5 patterns with 100% precision/recall on that fixture.
- Production Vite build passes; Docker Compose configuration parses successfully.
- Browser-checked: evidence inspection, sender exclusion/backtest, shadow approval, replay, confirmation, pause/resume and partial undo. Desktop and narrow layouts were visually inspected.

## Built with Codex

Codex established the branch workflow and implemented this foundation, its tests, CLI and CI checks from the supplied BRD/PRD. Verification commands are listed above; subsequent pull requests should record their own scope and results.
