# AGENT.md — ThemeForge agent entry point

ThemeForge is a theming toolkit for the user's own apps (and Claude working on them). It turns any app's existing look into 3-tier W3C design tokens, explores directions, and exports themes for every stack, plus a runtime so end users can switch themes.

## Parts
| Folder | What | Status |
|---|---|---|
| `python/` | `themeforge` package + `themeforge` CLI | being ported from GitForge |
| `js/` | `@spylaz/themeforge-runtime` + `<theme-picker>` | not started |
| `skill/` | Claude skill (SKILL.md + references) | being ported |

## Reading order
1. `readme.md` — what it is, its scope
2. `architecture.md` — package layout, config, CLI, runtime API
3. `glossary.md` — tokens, layers, directions, modes
4. `memory.md`, `decisions.md` — standing rules and past choices
5. `roadmap.md`, `todo.md` — what's open
6. `risks.md` — skeptic findings
7. `deployment.md`, `changelog.md` — as needed

## Hard rules
- **One fact, one place.** Link, don't copy.
- **Stack-neutral core.** Nothing in `python/` may assume one app: app-specific values (variable names, selectors, paths, layer lists) live in the consumer's `theme-builder/theme.config.json`.
- **Python is stdlib-only** (3.10+). **The JS runtime has no dependencies.**
- **Deterministic output.** The same tokens + config must give byte-identical files; GitForge's `styles.css` is the golden test.
- **Found vs invented.** Keep the `proposed` flag on any token the tool made up.
- Mark invented/sample values as placeholders and ask the user for real ones.
- After each change, keep `todo.md`, `changelog.md` and `decisions.md` current.

## How to run
```powershell
pip install -e python
themeforge --help
python -m unittest discover -s tests
```

## Analysis rules
- Source of truth for data: the token files (`*.tokens.json`) + `theme.config.json` of each consumer project.
- Ignore when analyzing: generated output (`mocks/`, `export/`, consumers' generated stylesheets).
- Changelog prefix: `[python]`, `[js]`, `[skill]`, `[root]`.
