# Interactive discovery

Branch: `codex/ui-interactions`, based on `codex/ui-refresh`.

The discovery screen now includes a playable workflow preview. Trigger and action nodes highlight in sequence, connectors fill, and completed steps receive a check. Users can pause, replay, select a step, or browse another workflow. The preview plays once when visible, pauses its timer offscreen, and does not autoplay with reduced motion enabled. It sends no actions or API mutations.

The activity timeline groups unique trigger events from pattern evidence by UTC day. Selecting a day reveals its routines and opens their details. Empty days have an explicit empty state. The chart displays 30 days and shifts forward when newer evidence exceeds that range. Cards and chart bars animate into view using the existing Motion dependency.

The top bar has a manual workspace refresh with feedback and a last-refresh tooltip. Workspace data also refreshes every 30 seconds while the document is visible and no mutation is in progress. Request revisions prevent stale reads from replacing newer data. Refresh preserves navigation, workflow selection and chart selection. These reads do not initiate account sync or external execution.

## Verification

- Production build and Prettier checks passed.
- Browser checks: play/pause/replay, selecting a workflow step, browsing workflows, selecting an activity day, opening its pattern detail, empty-day feedback, and successful manual refresh preserving the selected day.
- Responsive checks at 1365px and 390px; no horizontal overflow at 390px, and workflow and chart controls remain usable.
- No browser console warnings or errors during the final checks.
- Review server uses an isolated synthetic database; no live accounts or external actions were tested.

Screenshot: `ui-interactions.jpg`.
