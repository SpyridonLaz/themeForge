"""All tokens as CSS custom properties: :root (light), [data-theme="dark"], [data-density=...]."""
from ..tokens import load_merged, flatten_modes, to_css


def export(cfg, theme=None):
    theme = theme or cfg.default_theme
    return {f"{theme}.tokens.css": to_css(flatten_modes(load_merged(cfg.theme_files(theme))))}
