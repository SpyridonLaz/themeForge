# ThemeForge

Design tokens, colour palettes and themes for any app, whatever it is written in, plus runtime theme switching for the app's users.

- **`themeforge` CLI** (`python/`, alias `tb`): audit an app's current look, turn it into 3-tier W3C design tokens, generate theme directions, mock pages and an interactive editor, apply a theme to the app's stylesheet, import editor exports, and export themes (`css`, `json` for any language, `runtime`).
- **Runtime** (`js/`, `@spylaz/themeforge-runtime`): theme / light-dark-system / density switching for end users, saved user themes, and a drop-in `<theme-picker>`.
- **Claude skill** (`skill/`): the guided workflow (audit → tokens → mocks → decide → refine → apply) on top of the CLI.

Each app keeps its own `themeforge/theme.config.json` (older apps: `theme-builder/`). See `skill/references/config.md` and `skill/references/runtime.md`.

## Install
- Portable: App Suite Launcher, or the `themeforge-<version>-win-x64.zip` release; add its folder to PATH.
- From source: `pip install -e python` (Python 3.10+, no dependencies).

## Develop
```powershell
python -m unittest discover -s tests
cd js; node --test
```

## Release
Version lives in `python/pyproject.toml`, `python/themeforge/__init__.py` and `js/package.json` (CI checks all three against the tag). Commit, then `git tag v<version>` and `git push --follow-tags`; `.github/workflows/launcher-release.yml` builds `themeforge.exe` (`scripts/build-exe.ps1`) and publishes `themeforge-<version>-win-x64.zip` + `SHA256SUMS.txt`.
