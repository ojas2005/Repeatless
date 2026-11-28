# Repeatless interface refresh

Branch: `codex/ui-refresh`, based on `codex/discovery-ui`.

The interface uses an ink feature panel, slate surfaces, iris controls, jade success states and amber warnings. Text and surface colors follow the Radix color scale roles. Inter and Manrope are served locally through Fontsource; the app no longer requests Google Fonts at runtime.

## Public libraries and references

- [Motion layout animations](https://motion.dev/docs/react-layout-animations): navigation indicators, card layout changes, page entry/exit, count transitions and workflow steps.
- [Motion accessibility](https://motion.dev/docs/react-accessibility): `MotionConfig` and `useReducedMotion` respect the operating system preference.
- [Radix Colors scale roles](https://www.radix-ui.com/colors/docs/palette-composition/understanding-the-scale): backgrounds, borders, controls and text use the appropriate steps from slate, iris, jade and amber.
- [Radix Dialog](https://www.radix-ui.com/primitives/docs/components/dialog): modal semantics, focus trapping, Escape dismissal and nested approval dialogs. CSS state transitions animate entry and exit.
- [Radix Tabs](https://www.radix-ui.com/primitives/docs/components/tabs): arrow-key navigation and associated panels in pattern details.
- [Sonner](https://sonner.emilkowal.ski/): success notifications.
- [shadcn/ui sidebar](https://ui.shadcn.com/docs/components/base/sidebar): reviewed as a layout reference; the sidebar implementation is custom and uses Motion.

## Structure

- `components/Layout.jsx`: navigation, top bar and page headings.
- `components/Discovery.jsx`: metrics, recommendations, activity bars and search/filter states.
- `components/PatternDetail.jsx`: backtest, evidence, recipe, refinement and approval entry point.
- `components/WorkspacePages.jsx`: automation, run history and connection screens.
- `components/ui.jsx`: Radix dialog wrapper, app marks, statuses, animated values and shared states.
- `lib/format.js`: API helper, display formatting and pattern descriptions with support for generated explanations.

The fake profile, decorative workspace switcher and global demo badges have been removed. Activity graphs use evidence timestamps; counts and statuses come from the API. Sample-history context is confined to the relevant evidence and connection screens. Confirmations still distinguish simulated actions from live proposals.

## Motion and accessibility

Page transitions use short opacity/position changes; cards enter with a small stagger and lift on hover. Navigation and tab indicators move with spring transitions. Workflow connectors show a subtle animated flow. The reduced-motion media query disables CSS movement, and Motion respects the same user preference. Dialogs return focus to the invoking control; tab panels support arrow-key navigation. A skip link provides direct access to the page content.

## Verification

Run `npm run build --prefix frontend` and `npm run format:check --prefix frontend`.

Browser checks cover desktop/mobile layout, pattern tabs by keyboard, Escape dismissal and focus return, invalid refinement feedback, nested approval, historical replay and confirmation, navigation, connections and search/filter states. Browser testing uses the existing sample history and sends no external app actions.
