# Changelog

Newest first. Prefix entries with the part: `[root]`, `[python]`, `[js]`, `[skill]`.

## 2026-12-14
- [python] `themebuilder` package + `tb` CLI: engine moved from GitForge (tokens, baseline, contrast, audit); GitForge glue made generic and config-driven (`apply`, `verify`, `import`, `directions`, `mocks`, `export css|json|runtime`). GitForge's `styles.css` reproduced byte for byte (golden fixture `tests/fixtures/gitforge/`).
- [js] `@spylaz/theme-runtime`: `createThemeRuntime` (theme / light-dark-system / density, persistence, user themes as inline vars limited to the manifest) and `<theme-picker>`; demo in `examples/runtime-demo/`.
- [skill] SKILL.md and references call `tb`; new `config.md`, `runtime.md`; installed as a junction in `~/.claude/skills/theme-builder`.
- [root] GitForge migrated: `theme-builder/theme.config.json` replaces its scripts; old glue kept for reference in `tests/fixtures/gitforge/legacy/`.
- [root] Project kicked off with `/project-kickoff`: `CLAUDE.md` + `.agentic/` (AGENT, readme, roadmap, todo, decisions, changelog, memory, glossary, architecture, deployment, risks).
