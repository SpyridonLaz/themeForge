"""Turn a theme exported from the editor (*.tokens.css) into a token override layer.

Compares the export's light (:root…) and dark ([data-theme="dark"]) values with the
merged base theme and writes <tokens_dir>/<name>.tokens.json holding only the tokens
that differ. Options: colours only, skip token prefixes, keep single skipped tokens.
"""
import json
import os
import re

from .tokens import load_merged, flatten_modes, css_name, tokens_index

NAME_RE = re.compile(r"[a-z0-9][a-z0-9-]*")
ALIAS = re.compile(r"^\{([^{}]+)\}$")


def blocks(css):
    out = {}
    for sel, body in re.findall(r"([^{}]+)\{([^}]*)\}", re.sub(r"/\*.*?\*/", "", css, flags=re.S)):
        out[sel.strip()] = dict(re.findall(r"(--[\w-]+)\s*:\s*([^;]+);", body))
    return out


def is_colour(path, value):
    return path.startswith("color.") or bool(re.fullmatch(r"#[0-9a-fA-F]{3,8}", str(value).strip()))


def import_export(cfg, src, name, theme=None, layers=None, colours=False, skip=(), keep=(), force=False):
    """Returns (out_path, changed lines, unknown vars, dropped lines)."""
    names = cfg.theme_layers(theme, layers)
    if (name in names or name in cfg.data.get("base_layers", []) or name.startswith("direction-")
            or not NAME_RE.fullmatch(name)):
        raise ValueError(f"bad layer name {name!r}: use lowercase letters, digits and '-', not a layer already in use")
    used = {n for layers_ in cfg.themes.values() for n in layers_}
    if name in used:
        raise ValueError(f"layer {name!r} is used by a theme in the config; pick a new name")
    if os.path.exists(cfg.layer_file(name)) and not force:
        raise ValueError(f"{cfg.layer_file(name)} exists; pass --force to overwrite it")
    with open(src, encoding="utf-8") as fh:
        b = blocks(fh.read())
    light = next((v for k, v in b.items() if k.startswith(":root")), None)
    if light is None:
        raise ValueError(f"{src}: no :root block (light values) found")
    dark = b.get('[data-theme="dark"]', {})

    merged = load_merged(cfg.theme_files(theme, layers))
    index = tokens_index(merged)
    flat = flatten_modes(merged)
    cur_light, cur_dark = flat["light"], {**flat["light"], **flat["dark"]}
    by_css = {css_name(p): p for p in cur_light}

    cand, unknown, dropped = {}, [], []
    for var in dict.fromkeys([*light, *dark]):
        path = by_css.get(var)
        if not path:
            unknown.append(var)
            continue
        if path not in keep and any(path == s or path.startswith(s + ".") for s in skip):
            continue
        lv = light.get(var, str(cur_light[path])).strip()
        dv = dark.get(var, lv).strip()
        if colours and not is_colour(path, lv):
            if index[path][1] == "color" and (lv != str(cur_light[path]) or dv != str(cur_dark[path])):
                dropped.append(f"{path} ({lv} / {dv})")
            continue
        if lv == str(cur_light[path]) and dv == str(cur_dark[path]):
            continue
        cand[path] = (lv, dv)

    def raw(path, mode):  # the base token's own (unresolved) value for a mode
        tok = index[path][0]
        modes = (tok.get("$extensions") or {}).get("theme-builder", {}).get("modes", {})
        return str(modes.get("dark", tok["$value"]) if mode == "dark" else tok["$value"])

    def final(path, mode, seen=()):  # value after the layer: written value, else follow the base alias
        if path in cand:
            return cand[path][0 if mode == "light" else 1]
        m = ALIAS.match(raw(path, mode))
        if m and m.group(1) in index and m.group(1) not in seen:
            return final(m.group(1), mode, seen + (path,))
        return str(cur_light[path] if mode == "light" else cur_dark[path])

    # A base alias whose target already ends up at the exported value keeps following it.
    for path in list(cand):
        lv, dv = cand.pop(path)
        ml, md = ALIAS.match(raw(path, "light")), ALIAS.match(raw(path, "dark"))
        follows = ml and md and final(ml.group(1), "light") == lv and final(md.group(1), "dark") == dv
        if not follows:
            cand[path] = (lv, dv)

    tree, changed = {}, []
    for path, (lv, dv) in cand.items():
        node = tree
        for part in path.split("."):
            node = node.setdefault(part, {})
        node["$type"] = index[path][1] or "color"
        node["$value"] = lv
        if dv != lv:
            node["$extensions"] = {"theme-builder": {"modes": {"dark": dv}}}
        changed.append(f"{path}: {cur_light[path]} / {cur_dark[path]}  ->  {lv} / {dv}")

    tree["$description"] = f"{name}: imported from {os.path.basename(src)} on top of {' + '.join(names)}"
    out = cfg.layer_file(name)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(tree, fh, indent=2)
        fh.write("\n")
    return out, changed, unknown, dropped
