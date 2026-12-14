# ThemeForge

Theming toolkit: design tokens, colour palettes and themes for any app, plus runtime theme switching for end users.

## Goal
One tool to audit, tokenise, explore and apply a theme to any of the user's apps, whatever the language, and let the app's users switch themes.
**Success looks like (by ~2027-03):**
- tokens and palettes can be built for every app regardless of language (Python, C#, Rust, Electron/JS…)
- GitForge runs on it: `themeforge apply` writes its `styles.css` byte-identically, and its users can switch themes at runtime
- a second app is themed end to end with it
- at least one non-web exporter works

## Who it's for
The user's own apps and the agents working on them (via the Claude skill); the apps' end users (runtime switcher).

## Scope
| Item | What it does / contains | Priority |
|---|---|---|
| Token engine | load/merge layers, aliases, light/dark + density modes, flatten, validate | must |
| `themeforge` CLI | audit, baseline, directions, check (contrast), mocks + editor, apply, import, export, verify | must |
| Per-project config | `theme.config.json` replaces app-specific glue | must |
| Runtime | `@spylaz/themeforge-runtime`: setTheme/setMode/setDensity, persistence, OS dark/light, user themes, `<theme-picker>` | must |
| Claude skill | the workflow (audit → tokens → mocks → decide → refine → apply) calling `themeforge` | must |
| Exporters | CSS + JSON first; then egui, XAML, Qt QSS/QML, Flutter, Tailwind, SCSS, Slint, iced | should |

**Out of scope:** a hosted web service; a visual design tool beyond the generated editor; publishing to PyPI/npm (for now).

## Status
Port of existing code (GitForge `theme-builder/`) — started 2026-12-14.
