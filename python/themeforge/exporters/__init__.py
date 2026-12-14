"""Theme exporters. Each takes (cfg, theme) and returns {relative file name: text}."""
from . import css, flat_json, runtime

EXPORTERS = {"css": css.export, "json": flat_json.export, "runtime": runtime.export}
