# Deployment

## Distribution → private GitHub repo (planned)
Plan:
1. Python: `pip install -e <path>/python`, or `pip install "git+https://github.com/<owner>/themeforge#subdirectory=python"`.
2. JS: `"@spylaz/themeforge-runtime": "file:../themeForge/js"` from sibling projects; git dependency elsewhere.
3. Skill: installed into `~/.claude/skills/themeforge` from `skill/`.
4. Python and JS share one version; one git tag per release.

Not published to PyPI/npm (see `decisions.md` → Open).
