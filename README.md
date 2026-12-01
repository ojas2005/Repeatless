# Repeatless

Find repeated work across Gmail, Google Calendar, and Slack, draft a recipe, and backtest it before approval.

Implementation follows the supplied Repeatless BRD and PRD. The current build runs on synthetic demo data out of the box. With credentials in `.env` it also connects real Gmail, Google Calendar and Slack accounts over OAuth, backfills 30 days of metadata, names and drafts recipes with GPT (Responses API, Structured Outputs), and executes approved recipes on your real accounts with undo.

![Repeatless discovery screen](docs/app-preview.jpg)

## Run the release

Each [release](https://github.com/ojas2005/Repeatless/releases/latest) ships a Docker image for amd64 and arm64 and a prebuilt download that needs only Python. Both start on synthetic demo data. Without credentials no account can be connected and every run is a simulation, so nothing is sent.

```sh
docker run --rm -p 127.0.0.1:8000:8000 ghcr.io/ojas2005/repeatless:latest
```

Without Docker, download `repeatless-<version>.tar.gz` from the release, then:

```sh
tar xzf repeatless-<version>.tar.gz && cd repeatless-<version>
python3 -m venv .venv && .venv/bin/pip install -r requirements.lock
make serve
```

Open **http://localhost:8000** and follow [Try the complete demo](#try-the-complete-demo). The container shows times in UTC; add `-e TZ=Asia/Kolkata` (or your zone) to `docker run` to change that, and `-e OPENAI_API_KEY=...` to turn on chat-created automations. The container keeps its data until it is removed; `--rm` removes it on exit. Pushing a `v*` tag runs `.github/workflows/release.yml`, which runs the tests and eval, then publishes the image and the download.

## Run the web app from source

Prerequisites: Python 3.9+ and Node 20.19+ (Node 24 tested).

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements.lock
npm --prefix frontend ci
npm --prefix frontend run build
make serve
```

Open **http://127.0.0.1:8000**. FastAPI serves the built React app and API from the same origin. The first startup imports 210 synthetic events automatically. SQLite saves demo edits and run history in ignored `.local/repeatless.db`. Restarting preserves your work.

For frontend development, run `make serve` and `npm --prefix frontend run dev` in separate terminals, then use the Vite URL. Vite proxies `/api` to port 8000. After rebuilding frontend assets, reload the browser; restart the API after Python changes.

Optional Docker Compose setup with PostgreSQL:

```sh
docker compose up --build
```

Compose binds the app to localhost and keeps PostgreSQL inside its network. Its fixed password is for this local demo only. The Compose stack was run with Docker 29 on Apple Silicon: the 210 demo events load into PostgreSQL and the full review flow (exclude a sender, approve shadow mode, replay, confirm, undo) works. This is a single-user development workspace with no authentication; do not expose it publicly.

## Connect real accounts and GPT

1. `cp .env.example .env` and fill it in (it is git-ignored). Restart `make serve` after editing.
2. **Google (Gmail + Calendar):** a Google Cloud project with the Gmail and Calendar APIs enabled, an External consent screen in Testing mode with your account as a test user, and a *Web application* OAuth client with redirect URI `http://localhost:8000/api/oauth/callback`. Put its ID and secret in `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET`. Open the app at **http://localhost:8000** (not 127.0.0.1) so the redirect matches.
3. **Slack:** an app with user scopes `search:read` and `chat:write` and redirect URL `<PUBLIC_URL>/api/oauth/callback`. Slack only accepts HTTPS redirect URLs, so Slack needs `PUBLIC_URL` on HTTPS (for example a tunnel); not set up yet.
4. **GPT:** `OPENAI_API_KEY` (and optionally `OPENAI_MODEL`, default `gpt-5-mini`).

Connecting an app replaces its synthetic history with your real metadata. Tokens are Fernet-encrypted (`REPEATLESS_SECRET_KEY`, or a generated `.local/secret.key`). Disconnecting revokes the token and deletes the app's events, recipes and runs.

How live execution works:
- GPT receives only the mined recipe, counts and up to three redacted examples (sender domain, subject template). Its recipe is accepted only if it passes the validator, keeps the mined trigger and uses a subset of the mined actions; otherwise the mined recipe is kept.
- Historical replays are always simulated. The server polls connected accounts every `SYNC_SECONDS` (default 60), or on `POST /api/sync`; new matching activity creates a proposal for approved recipes. Confirming a proposal runs it on your real accounts. A recipe switched to `live` (`POST /api/patterns/{id}/approve` with `"mode": "live"`, only after shadow mode) runs without asking.
- Every dispatch checks the global pause. Runs are marked executing before dispatch (no double sends), HTTP calls retry with backoff, and failures are recorded in the run log with the actions completed so far. Undo removes labels, restores the inbox, deletes created events and Slack messages; forwards cannot be recalled.

## Create automations from chat

Choose **Create with chat** in a page header. Describe the routine with exact recipients, labels and channels, answer any clarification, then review the trigger, actions and backtest. **Save as draft** opens the existing review drawer; **Edit** requests a fresh proposal and **Discard** removes the unsaved proposal. Saved recipes appear in Discover and Automations as **Created from chat**, survive sync/restarts, and start as version 1 drafts.

The assistant needs `OPENAI_API_KEY` (optionally `OPENAI_MODEL`). Without a key, the panel explains setup and other features continue working. It sees chat and allowed capabilities, never tokens, stored email bodies or activity records. Safety checks run independently of the model:

- Only connected apps and granted permissions are available. Connections made before grant metadata was stored stay closed until their next token refresh records the granted scopes (within about an hour); demo mode uses demo-connected apps.
- Recipes must pass the strict allowlist, contain at most 10 actions, and use only recipient emails, channels and labels typed literally in user messages (case-insensitive). Assistant replies cannot authorize destinations. Quoted subjects and senders are untrusted data.
- Saving rechecks permissions and never executes. Shadow approval precedes live mode, wrong fires require acknowledgment, global pause blocks dispatch, and historical replays remain simulated.

Chat recipes have no mined evidence. Backtests compare against stored history; no matching triggers does not establish reliability. Daily/weekday times use the server's local timezone shown in the UI, and schedule backtests verify the entire action chain. Existing connector limits apply: emails have a fixed body and calendar holds are created for tomorrow at the execution hour. Tests use fake model outputs and synthetic accounts only.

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
| Events | 210 |
| Planted patterns found | 6 of 6 |
| Suggestions | 6 |
| Precision / recall | 100% / 100% |
| Backtests matching fixture ground truth | 6 of 6 |

The daily-update habit (an email sent around 19:00 IST on 18 of 20 days) becomes a clock-triggered recipe with 2 wrong fires. The invoice pattern fires 12 times, matches 11 historical sequences, and has 1 wrong fire. A structured `not_in` sender condition removes that wrong fire; the tests cover this refinement. Savings use fixed per-action estimates and credit only historical matches. Misses count supplied positive examples skipped by recipe filters or conditions; unknown real-world misses cannot be inferred from this fixture.

## Current boundaries

Without credentials this is a synthetic-data demo with deterministic names. Pending: the frontend controls for live accounts (connect buttons, Sync now, Go live, live run results; the API is ready), natural-language editing, schedule mining and push subscriptions (polling is used instead). Gmail label and archive actions are inferred from message state, so their timing is approximate; Gmail filters' labels count as your actions. Backfill reads at most 300 messages. Calendar holds created by recipes start the next day at the current hour. Historical replay simulates actions and never sends mail, posts messages or changes calendars. There is no Redis worker; runs execute in the API process and failed runs stay in the run log instead of a dead-letter queue. The API supports one demo workspace; authentication, migrations, multi-user authorization and production concurrency hardening are still needed.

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

- 46 tests pass across mining, validation, backtesting, persistence, approval/simulation safeguards, live connectors (with fakes) and the chat assistant.
- The seeded eval finds all 6 patterns (5 event-triggered, 1 daily habit) with 100% precision/recall on that fixture.
- Production Vite build passes. The Docker image and the PostgreSQL Compose stack were built and run; the review flow passed on PostgreSQL.
- Browser-checked: evidence inspection, sender exclusion/backtest, shadow approval, replay, confirmation, pause/resume and partial undo. Desktop and narrow layouts were visually inspected.

## Built with Codex

Codex established the branch workflow and implemented this foundation, its tests, CLI and CI checks from the supplied BRD/PRD. Verification commands are listed above; subsequent pull requests should record their own scope and results.
