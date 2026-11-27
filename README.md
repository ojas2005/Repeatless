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
