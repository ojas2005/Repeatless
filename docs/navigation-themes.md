# Navigation and appearance

Branch: `codex/navigation-themes`, based on `codex/ui-interactions`.

The shell now uses an inset evergreen sidebar, citrus active states, an expandable desktop rail, and a floating mobile navigation dock. Original SVG artwork provides the Repeatless mark, four route icons, appearance controls, refresh, guide and sidebar controls. Provider logos retain their recognizable identity.

Warm ivory surfaces in light mode become charcoal-green surfaces in dark mode. Purple colors and the Iris palette have been removed from the application styles. Semantic surface, text, action and chart tokens cover the workspace, drawers, dialogs, inputs, badges and notifications. The palette uses [Radix scale roles](https://www.radix-ui.com/colors/docs/palette-composition/understanding-the-scale) with Sand, Teal, Jade and Amber scales plus custom brand colors.

Light, Dark and Auto controls are in the expanded sidebar; a direct light/dark toggle remains available in the top bar at every size. Auto follows system appearance. The preference is stored locally, synchronized across tabs, and applied before React renders. Storage failures fall back to the in-memory preference.

Validation: production build, Prettier and whitespace checks pass. Browser checks covered 1440px desktop, 820px tablet and 390px mobile layouts; sidebar collapse/expand; route navigation; light and dark persistence after reload; Auto selection; dark drawer and form contrast. No horizontal page overflow or browser console errors were observed. No external account actions were executed.

Previews: `navigation-light.jpg` and `navigation-dark.jpg`.

Existing uncommitted interface refinements and backend work were preserved. This milestone remains in the working tree on its own branch so those earlier changes are not silently included in a commit.
