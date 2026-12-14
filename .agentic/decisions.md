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

## Superseded
| Was | Replaced by |
|---|---|
