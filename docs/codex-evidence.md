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
| 27 Nov 12:27, 13:54, 18:19; 28 Nov 13:12 | Guardian review (automatic approval review) | codex-auto-review | low | Reviews of agent actions |

Model and effort choices: gpt-6-sol at high effort for requirements and planning, where reasoning about scope mattered most; gpt-6-astra at high effort for implementation; the lightweight codex-auto-review model at low effort for routine approval reviews of agent actions.

## Lifecycle coverage

| Stage | What happened | Evidence |
| --- | --- | --- |
| Understand | Idea turned into a BRD and PRD | BRD/PRD session; `Repeatless BRD and PRD.docx` |
| Plan | Branch workflow, milestones and agent rules | `fe29b24`, `AGENTS.md`, README "Branch workflow" |
| Build: discovery | Deterministic miner, recipe validator, backtester | `c1085f8`, PR #1 |
| Build: API | FastAPI, persistence, recipe editing | `b53ea79`, PR #2 |
| Build: approval | Shadow simulation, run history, pause | `4ad6bd4`, PR #3 |
| Build: web app | React/Vite discovery and approval UI | `7bf8d2f`, PR #4, `docs/app-preview.jpg` |
| Design iteration | Palette and motion redesign, interactive previews, navigation and themes | PRs #5, #6, #8; `docs/navigation-themes.md` |
| Test and evaluate | Unit tests, seeded eval (6/6 patterns, 100% precision/recall), CI gate | `tests/`, `make eval`, `.github/workflows/ci.yml` |
| Review | Codex automatic review of agent actions | Guardian review sessions |
| Ship | Dockerfile and Compose | `Dockerfile`, `compose.yaml` |
| Automate | OAuth connectors, GPT drafting, live approval-gated execution | PR #7; see "Other tools" |

## Other tools

Some work was done with another AI coding assistant rather than Codex:

- OAuth connectors, GPT drafting and the live execution layer (`repeatless/connectors.py`, `repeatless/drafting.py`, the `repeatless/execution.py` rewrite, `tests/test_live.py`) and the Google Cloud OAuth setup (PR #7).
- A UI pass removing templated patterns (dot markers, spaced uppercase labels, boxed cards) and adding blur-fade and sliding-hover animations. It was merged together with Codex's navigation and themes work in PR #8.
- Publishing the repository and opening the pull requests.
