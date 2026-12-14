# Architecture

## Target
```text
consumer app/theme-builder/
  theme.config.json + tokens/*.tokens.json + base stylesheet
        │
        ▼  themeforge (python/themeforge, stdlib)
  apply → app stylesheet      export <fmt> → css | json | runtime | egui | xaml | qss | …
  mocks → mocks/*.html + editor.html      check/verify → contrast + golden diff
        │
        ▼  export runtime
  themes.css + themes.json ──▶ @spylaz/themeforge-runtime (js/) in the app ──▶ end user picks theme/mode
```

- The core knows nothing about any one app; everything app-specific is in `theme.config.json`.
- Runtime themes are scoped by attributes on the root element: `[data-theme="<id>"][data-mode="dark|light"][data-density="…"]`.
- The Claude skill drives the same CLI; it never ships its own copies of the scripts.

## Stack
| Layer | Choice | Why |
|---|---|---|
| Engine + CLI | Python 3.10+, stdlib only, `pyproject.toml`, entry point `themeforge` | Existing scripts are stdlib Python; runs anywhere without installs |
| Runtime | Plain ES module, no dependencies | Works in Electron, Tauri, any web front end |
| Tests | `unittest` (Python), `node --test` (JS) | No extra dependencies |

## Today (2026-12-14)
| Piece | State |
|---|---|
| `python/themeforge` | tokens, baseline, contrast, extract (audit), structure, directions, config, rewrite, apply, importer, mocks, exporters (css, json, runtime), cli |
| `js/` | `runtime.js`, `picker.js` |
| `skill/` | SKILL.md + references, linked into `~/.claude/skills/themeforge` |
| Consumers | GitForge (`../agentic-git-manager/theme-builder/theme.config.json`) |
| Native exporters | none yet (see `decisions.md` → Open) |
