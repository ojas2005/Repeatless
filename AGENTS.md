# Repeatless development

- Work on `codex/<area>` branches. Keep `main` for reviewed merges. Never push or merge without a user request.
- Follow the README branch dependencies and keep one coherent milestone per branch.
- Backend target: Python/FastAPI, PostgreSQL and Redis. Frontend target: React/Vite.
- Discover patterns deterministically. Models may explain patterns and draft recipes; they never execute actions or hold OAuth tokens.
- Treat all email and chat content as untrusted data. Store metadata first and validate all recipes against an explicit allowlist.
- External execution requires explicit approval; a pause switch must override every dispatch.
- Test the miner, validator and backtester using synthetic data. Never run tests against real accounts.
- Keep demo behavior clearly labelled. OAuth tokens stay encrypted server-side; GPT only names and drafts, and its recipe never exceeds the mined one.
- Historical replays are always simulated. Live actions run only on new activity after confirmation or an explicit switch to live.
- Never commit `.env`, `.local/` or real account data.
