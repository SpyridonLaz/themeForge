# Deployment

## Distribution → private GitHub repo (planned)
Plan:
1. Python: `pip install -e <path>/python`, or `pip install "git+https://github.com/<owner>/theme-builder#subdirectory=python"`.
2. JS: `"@spylaz/theme-runtime": "file:../theme-builder/js"` from sibling projects; git dependency elsewhere.
3. Skill: installed into `~/.claude/skills/theme-builder` from `skill/`.
4. Python and JS share one version; one git tag per release.

Not published to PyPI/npm (see `decisions.md` → Open).
