"""Generate direction override layers from a compact spec (JSON).

Spec:
{
  "structure": {"radius.control": ["dimension", "2px"], ...},     # optional: override default structure layer
  "directions": {
    "<name>": {
      "why": "one-line rationale",
      "colors": {"color.bg.canvas": ["#light", "#dark"], ...},     # semantic colours it changes
      "structure": {"radius.control": "2px",
                    "size.row": {"value": "22px", "modes": {"compact": "20px"}}, ...}
    }
  }
}
Writes direction-<name>.tokens.json per direction and structure.tokens.json. New colour
primitives live under color.<name>.* so directions never collide.
"""
import json
import os

from .baseline import prim_name
from .structure import STRUCTURE


def set_path(tree, path, value):
    node = tree
    for p in path.split(".")[:-1]:
        node = node.setdefault(p, {})
    node[path.split(".")[-1]] = value


def build(spec):
    """Returns {file name: tree}."""
    structure = dict(STRUCTURE)
    for path, tv in (spec.get("structure") or {}).items():
        structure[path] = tuple(tv)
    files = {}
    for name, d in (spec.get("directions") or {}).items():
        out, taken, prims = {"$description": d.get("why", name)}, {}, {}

        def prim(h, name=name, out=out, taken=taken, prims=prims):
            h = h.lower()
            if h not in prims:
                prims[h] = f"color.{name}.{prim_name(h, taken)}"
                set_path(out, prims[h], {"$type": "color", "$value": h})
            return "{" + prims[h] + "}"

        for path, (light, dark) in (d.get("colors") or {}).items():
            tok = {"$type": "color", "$value": prim(light)}
            if dark.lower() != light.lower():
                tok["$extensions"] = {"theme-builder": {"modes": {"dark": prim(dark)}}}
            set_path(out, path, tok)
        for path, val in (d.get("structure") or {}).items():
            v, modes = (val["value"], val.get("modes")) if isinstance(val, dict) else (val, None)
            typ = structure.get(path, ("dimension",))[0]
            tok = {"$type": typ, "$value": v}
            if modes:
                tok["$extensions"] = {"theme-builder": {"modes": modes}}
            set_path(out, path, tok)
        files[f"direction-{name}.tokens.json"] = out

    struct = {"$description": "Shape, type, depth and layout tokens; defaults equal the shipped app."}
    for path, (typ, val) in structure.items():
        set_path(struct, path, {"$type": typ, "$value": val, "$extensions": {"theme-builder": {"proposed": True}}})
    files["structure.tokens.json"] = struct
    return files


def write(spec, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    written = []
    for fname, tree in build(spec).items():
        with open(os.path.join(out_dir, fname), "w", encoding="utf-8", newline="\n") as fh:
            json.dump(tree, fh, indent=2)
        written.append(fname)
    return written
