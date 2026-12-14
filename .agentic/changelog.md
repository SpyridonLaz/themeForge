# Changelog

Newest first. Prefix entries with the part: `[root]`, `[python]`, `[js]`, `[skill]`.

## 2026-12-14
- [root] v0.1.1: release workflow fails on test errors, console-aware pause, root-level config folders, case-insensitive home folder.
- [root] Launcher-ready: `themeforge.exe` build (`scripts/build-exe.ps1`), `launcher-release.yml` (tag v* → tests, build, `themeforge-<v>-win-x64.zip` + `SHA256SUMS.txt`), `launcher-entry.json`, icon. With no arguments, the exe shows help and waits for Enter only when it owns its console.
- [python] Root-level `theme.config.json` keeps its default folders in `theme-builder/`; the home-folder name check ignores case.
- [root] Renamed theme-builder → ThemeForge: folder `themeForge/`, package/CLI `themeforge` (alias `tb`), npm `@spylaz/themeforge-runtime`, skill `themeforge`. Apps may keep their config in `theme-builder/` or use `themeforge/`; the token `$extensions` key stays `theme-builder` (file format).
- [python] `themeforge` package + `themeforge` CLI: engine moved from GitForge (tokens, baseline, contrast, audit); GitForge glue made generic and config-driven (`apply`, `verify`, `import`, `directions`, `mocks`, `export css|json|runtime`). GitForge's `styles.css` reproduced byte for byte (golden fixture `tests/fixtures/gitforge/`).
- [js] `@spylaz/themeforge-runtime`: `createThemeRuntime` (theme / light-dark-system / density, persistence, user themes as inline vars limited to the manifest) and `<theme-picker>`; demo in `examples/runtime-demo/`.
- [skill] SKILL.md and references call `themeforge`; new `config.md`, `runtime.md`; installed as a junction in `~/.claude/skills/themeforge`.
- [root] GitForge migrated: `theme-builder/theme.config.json` replaces its scripts; old glue kept for reference in `tests/fixtures/gitforge/legacy/`.
- [root] Project kicked off with `/project-kickoff`: `CLAUDE.md` + `.agentic/` (AGENT, readme, roadmap, todo, decisions, changelog, memory, glossary, architecture, deployment, risks).
