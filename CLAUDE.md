# ThemeForge

Reusable theming toolkit: builds design tokens, colour palettes and themes for any app, whatever its language (Python, C#, Rust, Electron/JS…), and gives end users runtime theme switching. Extracted from GitForge (`../agentic-git-manager/theme-builder/`).

- **python** = `python/` — stdlib package `themeforge`, CLI `themeforge`, short alias `tb` (audit, baseline, directions, check, mocks, apply, import, export, verify).
- **js** = `js/` — `@spylaz/themeforge-runtime`: dependency-free runtime theme switching + `<theme-picker>`.
- **skill** = `skill/` — the Claude `ThemeForge` skill; it calls `themeforge`.

One private GitHub repo for all three parts. Shared knowledge lives in `.agentic/` next to this file. Start at `.agentic/AGENT.md`; it has the reading order and hard rules. Open questions are in `.agentic/decisions.md` → Open.

Workspace-wide preferences and lessons: `../.agentic/AGENT.md`.
