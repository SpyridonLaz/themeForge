# Decisions

Never re-propose a rejected or superseded idea without new information.

## Open (ask the user; recommendation in brackets)
| Question | Options |
|---|---|
| Which native exporter first? | **[egui (App Suite Launcher)]** · XAML (C#) · Qt QSS/QML · Flutter |
| Publish to PyPI / npm? | **[not yet — install from git/path]** · publish now |
| GitForge: turn on the `1px solid` → `var(--border-width)` rewrite? Its old regex never matched (a literal backspace where `\b` was meant), so `border.width` has no effect today; turning it on changes how directions look | **[yes, as a separate GitForge change, after checking the mocks]** · leave off |
| Licence | **[none while private]** · MIT |

## Standing
| Date | Decision | Why |
|---|---|---|
| 2026-12-14 | Skill + CLI + runtime theme switching, in one project | User choice |
| 2026-12-14 | One private GitHub repo with `python/`, `js/`, `skill/` | User choice |
| 2026-12-14 | Names: ThemeForge; Python `themeforge`, CLI `themeforge` (alias `tb`), npm `@spylaz/themeforge-runtime`, skill `themeforge` | User choice (renamed from theme-builder the same day) |
| 2026-12-14 | Must cover every app language (Python, C#, Rust, Electron/JS…) through exporters | User choice |
| 2026-12-14 | App-specific glue becomes per-project `theme.config.json` | Plan; keeps the core stack-neutral |
| 2026-12-14 | GitForge is the first consumer and the golden test | Plan |
| 2026-12-14 | Released through App Suite Launcher as a portable `themeforge.exe` (PyInstaller onedir console); the zip also carries `runtime/` and `skill/`. Id `themeforge`, colour `#E8743B` | User choice |
| 2026-12-14 | Version source: `python/pyproject.toml` + `themeforge/__init__.py` + `js/package.json`, kept equal; CI fails a tag that doesn't match all three | launcher-ready |
| 2026-12-14 | Data location: none. The exe stores nothing of its own and only writes into the app folder it is run in | launcher-ready (contract: never write next to the exe) |

## Superseded
| Was | Replaced by |
|---|---|
