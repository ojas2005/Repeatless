# Codex Evidence Pack

Sources: local Codex session logs (`~/.codex/sessions`, model and reasoning effort recorded per turn) and this repository's git history. Every milestone was built on its own branch and merged through a pull request.

## Sessions and models

| When (IST) | Codex thread | Model | Reasoning effort | Output |
| --- | --- | --- | --- | --- |
| 27 Nov 11:39 | Draft app automation BRD and PRD | gpt-6-sol | high | `Repeatless BRD and PRD.docx` |
| 27 Nov 12:13–12:14 | Start building the application | gpt-6-sol | high | Plan and branch-per-milestone workflow |
| 27 Nov 12:14–13:53 | Start building the application | gpt-6-astra | high | `fe29b24` → `7bf8d2f` (PRs #1–#4) |
| 27 Nov 18:06–18:14 | Same thread: "this website is too static" | gpt-6-astra | high | `6495804` Radix palette and Motion redesign (PR #5) |
| 28 Nov 13:12–13:14 | Same thread: continue | gpt-6-astra | high | `557d785` workflow previews and activity exploration (PR #6) |
| 28 Nov 15:26–15:33 | Same thread: new navigation, sidebar and colour palette | gpt-6-astra | high | Navigation shell, Light/Dark/Auto themes, SVG icons (part of PR #8) |
| 28 Nov 22:50–23:03 | Same thread: create automations from chat | gpt-6-astra | high | Plan, assistant backend and safety gate, chat panel, 13 new tests, mobile browser check (PR #15; turn interrupted before its commit) |
| 29 Nov 04:17–04:24 | Same thread: redesign the layout, logo, sidebar, top bar and palette with the Taste skill | gpt-6-astra | high | Installed the Taste skill, cool-grey-cobalt palette, Outfit and DM Mono, new logo, sidebar and top bar, `workspace.css` (PR #18; stopped at the usage limit before its browser check and commit) |
| 1 Dec 22:53, 22:54–22:55, 23:32–23:33; 4 Dec 20:58 | Record the v1.0.0 release in the evidence pack (CLI) | gpt-6-astra | low | On 1 Dec, the 22:53 session stopped at the sandbox without changes, the 22:54–22:55 session recorded the release and opened pull request #21, and the 23:32–23:33 session added a Guardian review time and clarified the release wording; the 4 Dec session corrected the session and review times (pull request #22). |
| 27 Nov 12:27, 13:54, 18:19; 28 Nov 13:12, 15:30, 17:33, 22:59–23:03; 29 Nov 04:19; 1 Dec 22:54, 23:33; 4 Dec 20:58 | Guardian review (automatic approval review) | codex-auto-review | low | Reviews of agent actions |

Model and effort choices: gpt-6-sol at high effort for requirements and planning, where reasoning about scope mattered most; gpt-6-astra at high effort for implementation; the lightweight codex-auto-review model at low effort for routine approval reviews of agent actions; low effort is used for documentation-only updates.

## Lifecycle coverage

| Stage | What happened | Evidence |
| --- | --- | --- |
| Understand | Idea turned into a BRD and PRD | BRD/PRD session; `Repeatless BRD and PRD.docx` |
| Plan | Branch workflow, milestones and agent rules | `fe29b24`, `AGENTS.md`, README "Branch workflow" |
| Build: discovery | Deterministic miner, recipe validator, backtester | `c1085f8`, PR #1 |
| Build: API | FastAPI, persistence, recipe editing | `b53ea79`, PR #2 |
| Build: approval | Shadow simulation, run history, pause | `4ad6bd4`, PR #3 |
| Build: web app | React/Vite discovery and approval UI | `7bf8d2f`, PR #4, `docs/app-preview.jpg` |
| Build: chat automations | Plain-English requests become recipes limited to connected apps and granted scopes, with a server-side safety gate | PR #15, `repeatless/assistant.py`, `tests/test_assistant.py` |
| Design iteration | Palette and motion redesign, interactive previews, navigation and themes, template clean-up, Taste skill redesign | PRs #5, #6, #8, #16, #18; `docs/navigation-themes.md` |
| Test and evaluate | 46 unit tests with fakes and synthetic data, seeded eval (6/6 patterns, 100% precision/recall), end-to-end browser checks, CI gate | `tests/`, `make eval`, PR #14, `.github/workflows/ci.yml` |
| Review | Codex automatic review of agent actions | Guardian review sessions |
| Ship | Dockerfile and Compose; a version tag publishes a Docker image for amd64 and arm64 and a Python-only download | `Dockerfile`, `compose.yaml`, `.github/workflows/release.yml`, PR #20, [v1.0.0 release](https://github.com/ojas2005/Repeatless/releases/tag/v1.0.0), [workflow run 46694212063](https://github.com/ojas2005/Repeatless/actions/runs/46694212063) |
| Automate | OAuth connectors, GPT drafting, live approval-gated execution, daily habit discovery | PRs #7, #11, #13; see "Other tools" |

## Release

The [v1.0.0 release](https://github.com/ojas2005/Repeatless/releases/tag/v1.0.0) provides a Docker image and the Python-only download [repeatless-v1.0.0.tar.gz](https://github.com/ojas2005/Repeatless/releases/download/v1.0.0/repeatless-v1.0.0.tar.gz).

```sh
docker run --rm -p 127.0.0.1:8000:8000 ghcr.io/ojas2005/repeatless:latest
```

Verified by Codex with `gh release view v1.0.0` and `gh run view 46694212063`: the release URL and asset, and the successful [Release workflow run 46694212063](https://github.com/ojas2005/Repeatless/actions/runs/46694212063) for tag `v1.0.0`. Its `bundle` job ran tests, eval, the frontend build and Python-only packaging; its `publish` job published the multi-platform image and GitHub release.

Verified outside Codex: `ghcr.io/ojas2005/repeatless:1.0.0` (also tagged `latest`) and the download are readable without signing in. The published image was pulled and run for `linux/arm64` and `linux/amd64`; both served the demo with 210 events and 6 patterns. Codex did not re-run Docker.

## Other tools

Some work was done with another AI coding assistant rather than Codex:

- OAuth connectors, GPT drafting and the live execution layer (`repeatless/connectors.py`, `repeatless/drafting.py`, the `repeatless/execution.py` rewrite, `tests/test_live.py`) and the Google Cloud OAuth setup (PR #7).
- A UI pass removing templated patterns (dot markers, spaced uppercase labels, boxed cards) and adding blur-fade and sliding-hover animations. It was merged together with Codex's navigation and themes work in PR #8.
- Connect buttons for Google OAuth (PR #11) and live Gmail and Calendar sign-in testing.
- Daily habit discovery: time-of-day routines across Gmail, Slack and Calendar become clock-triggered recipes (PR #13), after a hand-made scheduled email (PR #12) that it replaced, plus fixes from an end-to-end test (PR #14).
- Finishing Codex's interrupted chat-automations turn (PR #15): code review, a browser test with a fake model, recording granted scopes on token refresh so existing connections gain chat permissions, a proposal-card fix, the final checks and the commit.
- A UI pass following interface-design and web-interface guidelines (PR #16): sidebar labels and numbers, numbered step tiles, CSS title case and small status text.
- Finishing Codex's redesign after it hit its usage limit (PR #18): browser checks in both themes at three widths, removing unused artwork and font packages, matching the browser theme colour, keeping the factual page descriptions and the commit.
- The runnable release (PR #20): the tag-triggered release workflow, a non-root multi-platform image, the Python-only download, and the first run of the Docker image and the PostgreSQL Compose stack.
- Publishing the repository, opening the pull requests and this evidence pack.
