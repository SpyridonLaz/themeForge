"""Per-project configuration: <project>/themeforge/theme.config.json
(older apps: <project>/theme-builder/theme.config.json, still found).

Everything app-specific (paths, variable names, selectors, layer lists, rewrite rules)
lives in that file, so the package itself never assumes one app. Paths in the config
are relative to the project root, which is the config file's folder joined with
"root" (default ".." for <project>/themeforge|theme-builder/theme.config.json, "." otherwise).
Default output folders (tokens, export, mocks) sit next to the config file
(for a root-level theme.config.json: in <root>/theme-builder/).
"""
import json
import os

HOME_DIRS = ("themeforge", "theme-builder")
CANDIDATES = tuple(os.path.join(d, "theme.config.json") for d in HOME_DIRS) + ("theme.config.json",)


class ConfigError(Exception):
    pass


class Config:
    def __init__(self, path, data):
        self.path = os.path.abspath(path)
        self.data = data
        here = os.path.dirname(self.path)
        in_home = os.path.basename(here).lower() in HOME_DIRS
        default_root = ".." if in_home else "."
        self.root = os.path.normpath(os.path.join(here, data.get("root", default_root)))
        # Default place for tokens, export, mocks: the config's own folder, or for a
        # root-level theme.config.json <root>/theme-builder (as before the rename).
        self.home = here if in_home else os.path.join(here, "theme-builder")
        self.tokens_dir = self.p(data.get("tokens_dir", os.path.join(self.home, "tokens")))

    def p(self, rel):
        """Resolve a project-relative path."""
        return rel if os.path.isabs(rel) else os.path.normpath(os.path.join(self.root, rel))

    def section(self, name):
        sec = self.data.get(name)
        if not isinstance(sec, dict):
            raise ConfigError(f"{self.path}: missing section {name!r}")
        return sec

    def layer_file(self, name):
        if name.endswith(".json"):
            return self.p(name)
        return os.path.join(self.tokens_dir, f"{name}.tokens.json")

    @property
    def themes(self):
        return self.data.get("themes") or {}

    @property
    def default_theme(self):
        d = self.data.get("default_theme")
        if d:
            return d
        if self.themes:
            return next(iter(self.themes))
        raise ConfigError(f"{self.path}: no themes defined")

    def theme_layers(self, theme=None, layers=None):
        """Layer names for a theme: base_layers + the theme's own (or explicit layers)."""
        base = list(self.data.get("base_layers", []))
        if layers is not None:
            return base + list(layers)
        theme = theme or self.default_theme
        if theme not in self.themes:
            raise ConfigError(f"unknown theme {theme!r}; known: {', '.join(self.themes) or 'none'}")
        return base + list(self.themes[theme])

    def theme_files(self, theme=None, layers=None):
        files = [self.layer_file(n) for n in self.theme_layers(theme, layers)]
        missing = [f for f in files if not os.path.isfile(f)]
        if missing:
            raise ConfigError("missing token file(s): " + ", ".join(missing))
        return files


def find_config(explicit=None, start=None):
    if explicit:
        if not os.path.isfile(explicit):
            raise ConfigError(f"config not found: {explicit}")
        path = explicit
    else:
        d = os.path.abspath(start or os.getcwd())
        path = None
        while True:
            for c in CANDIDATES:
                if os.path.isfile(os.path.join(d, c)):
                    path = os.path.join(d, c)
                    break
            if path or os.path.dirname(d) == d:
                break
            d = os.path.dirname(d)
        if not path:
            raise ConfigError("no theme-builder/theme.config.json or themeforge/theme.config.json found here or in a parent folder")
    with open(path, encoding="utf-8") as fh:
        try:
            data = json.load(fh)
        except json.JSONDecodeError as e:
            raise ConfigError(f"{path}: invalid JSON: {e}") from e
    if not isinstance(data, dict):
        raise ConfigError(f"{path}: top level must be an object")
    return Config(path, data)
