"""Resolved tokens as flat JSON per mode: {"light": {path: value}, "dark": {...changed}, ...}.

Readable from any language (Python, C#, Rust, Dart, C++…) without a token resolver.
"""
import json

from ..tokens import load_merged, flatten_modes


def export(cfg, theme=None):
    theme = theme or cfg.default_theme
    flat = flatten_modes(load_merged(cfg.theme_files(theme)))
    return {f"{theme}.tokens.flat.json": json.dumps(flat, indent=2, ensure_ascii=False) + "\n"}
