# Power tools site system

The family's public name is "Power Tools for AI agents": use it in full wherever a visitor reads it, because
"Power tools" alone finds drills and games. Each page title is the tool's name plus what it does
("PowerSpawn: run AI coding agents from one place"), the same words on the site, in the README
and in the MCP Registry.

This folder is shared by the nine Power tools sites (PowerFlow, PowerPlan, PowerBoard,
PowerSpawn, PowerChannel, PowerScroll, PowerRoadmap, PowerConsensus, PowerGit). Every repository has an
identical copy at `site/family/` (PowerGit, whose site is a Vite app: `website/public/family/`). **Change it in one repository, then copy the
folder to the other eight**, so the family stays one family.

| File | What it does |
|---|---|
| `power.css` | Tokens (palette, type, tool hues), light/dark, and the components below |
| `power.js` | Renders the family bar and the "Power tools" section, the theme switch, copy buttons, tool marks |
| `fonts/` | Recursive and Inter (SIL OFL), self-hosted: no font CDN |
| `marks/*.svg` | One favicon per tool |
| `power-tools-*.svg` | The family diagram (light and dark) |

A page opts in with `<html data-tool="flow|plan|board|spawn|channel|scroll|roadmap|consensus|git">`,
links `family/power.css` and `family/power.js`, and places
`<div data-pt-familybar></div>` at the top and `<div data-pt-family="family/"></div>`
before the footer. The tool's hue then colours its mark, kickers, links and the
stripe on its frames.

Rules:

- Palette from PowerScroll's diagram tokens: TINT `#EEF1F0`, INK `#14181A`,
  RULE `#C3CBC9`. FAULT `#B4552D` marks a thing that needs you, never decoration.
- Screenshots come from the running app, framed like an app diagram: title band,
  hairline, mono badge saying where the capture came from.
- Check both light and dark before publishing. The theme switch cycles
  Auto, Light, Dark and is remembered in `localStorage` (`power-tools-theme`).

Components: `.pt-hero` (`.pt-hero-title`, `.pt-hero-copy`, `.pt-hero-figure`),
`.pt-section` / `.pt-section-alt`, `.pt-section-head`, `.pt-kicker`, `.pt-display`,
`.pt-lede`, `.pt-split`, `.pt-grid-2/3/4`, `.pt-card`, `.pt-steps`, `.pt-ticks`,
`.pt-frame`, `.pt-badge`, `.pt-code`, `.pt-cmd` (+ `.pt-copy[data-copy]`),
`.pt-table`, `.pt-faq`, `.pt-btn` / `.pt-btn-quiet`, `.pt-link`, `.pt-footer`,
`.pt-light-only` / `.pt-dark-only` for image pairs.
