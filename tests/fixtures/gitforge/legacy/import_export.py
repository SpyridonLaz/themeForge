"""Turn a theme exported from editor.html (*.tokens.css) into a token override file.

  python theme-builder/tokens/import_export.py <export.tokens.css> <name> [base parts...]
      [--colours] [--skip <token path prefix>]... [--keep <token path>]...

--colours takes only colour tokens; --skip leaves tokens under a prefix (e.g. color.bg)
at the base value; --keep brings one skipped token back (e.g. color.bg.selected).

Compares the export's light (:root) and dark ([data-theme="dark"]) values with the
merged base theme (default: crisp refine-crisp) and writes tokens/<name>.tokens.json
holding only the tokens that differ. Apply it on top of the base:

  python theme-builder/apply_theme.py crisp refine-crisp <name>
"""
import json
import os
import re
import sys

TB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(TB, "scripts"))
from build_tokens import load_merged, flatten_modes, css_name, tokens_index  # noqa: E402

ALIAS = re.compile(r"^\{([^{}]+)\}$")


def blocks(css):
    out = {}
    for sel, body in re.findall(r"([^{}]+)\{([^}]*)\}", re.sub(r"/\*.*?\*/", "", css, flags=re.S)):
        out[sel.strip()] = dict(re.findall(r"(--[\w-]+)\s*:\s*([^;]+);", body))
    return out


def is_colour(path, value):
    return path.startswith("color.") or bool(re.fullmatch(r"#[0-9a-fA-F]{3,8}", str(value).strip()))


def main(src, name, parts, colours=False, skip=(), keep=()):
    with open(src, encoding="utf-8") as fh:
        b = blocks(fh.read())
    light = next((v for k, v in b.items() if k.startswith(":root")), None)
    if light is None:
        sys.exit(f"{src}: no :root block (light values) found")
    dark = b.get('[data-theme="dark"]', {})
    if name in parts or name in ("baseline", "structure") or name.startswith("direction-") or not re.fullmatch(r"[a-z0-9][a-z0-9-]*", name):
        sys.exit(f"bad layer name {name!r}: use lowercase letters, digits and '-', not a base part")

    files = [os.path.join(TB, "tokens/baseline.tokens.json"), os.path.join(TB, "tokens/structure.tokens.json")]
    files += [os.path.join(TB, f"tokens/{'direction-' + p if i == 0 else p}.tokens.json") for i, p in enumerate(parts)]
    merged = load_merged(files)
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
        modes = tok.get("$extensions", {}).get("theme-builder", {}).get("modes", {})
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

    tree["$description"] = f"{name}: imported from {os.path.basename(src)} on top of {' + '.join(parts)}"
    out = os.path.join(TB, f"tokens/{name}.tokens.json")
    with open(out, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(tree, fh, indent=2)
        fh.write("\n")
    print(f"wrote {out}: {len(changed)} tokens changed")
    print("\n".join(changed))
    if unknown:
        print("ignored (no such token):", " ".join(unknown))
    if dropped:
        print("not imported by --colours (colour tokens whose value is not a hex colour):", "; ".join(dropped))


if __name__ == "__main__":
    args, opts = [], {"skip": [], "keep": []}
    it = iter(sys.argv[1:])
    colours = False
    for a in it:
        if a == "--colours":
            colours = True
        elif a in ("--skip", "--keep"):
            opts[a[2:]].append(next(it))
        else:
            args.append(a)
    if len(args) < 2:
        sys.exit(__doc__)
    main(args[0], args[1], args[2:] or ["crisp", "refine-crisp"], colours, tuple(opts["skip"]), tuple(opts["keep"]))
