"""Build mock pages (one per direction) and the interactive editor (config section "mocks").

Config "mocks" keys:
  title, search, editor_search, note      page texts
  app_css                                 the app's hand-written stylesheet (project-relative)
  strip_selectors                         theme blocks to drop from it (e.g. ":root", ":root.light")
  rewrite                                 rewrite pipeline pointing literals at tokens (see rewrite.py)
  append                                  extra CSS files appended (structure layer, frame, gallery)
  tokenized_css_out                       optional: write the tokenised app CSS here
  dom, screens, dom_replace               rendered DOM JSON {key: html}, [[key, title]], [[old, new]]
  gallery                                 optional HTML file with a component gallery
  out_dir, editor_out                     where pages go
  editor_preview_css                      extra CSS for the editor preview
  directions                              [{"name", "file", "layers": [...], "why"?}]
The app's variable names are aliased to token variables via css.var_map.
"""
import html
import json
import os
import re

from . import rewrite
from .tokens import load_merged, flatten_modes, to_css

ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")


def _read(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read().replace("\r", "")


def tokenized_css(cfg):
    m = cfg.section("mocks")
    vm = (cfg.data.get("css") or {}).get("var_map", {})
    css = _read(cfg.p(m["app_css"]))
    for sel in m.get("strip_selectors", []):
        css = re.sub(r"(?m)^" + re.escape(sel) + r"\s*\{[^{}]*\}\n?", "", css, count=1)
    alias = (":root {\n" + "\n".join(f"  {k}: var(--{v});" for k, v in vm.items()) + "\n}\n") if vm else ""
    css = rewrite.run(css, m.get("rewrite"))
    for f in m.get("append", []):
        css += _read(cfg.p(f))
    return alias + css


def screens_html(cfg):
    m = cfg.section("mocks")
    if not m.get("dom"):
        return ""
    with open(cfg.p(m["dom"]), encoding="utf-8") as fh:
        dom = json.load(fh)
    out = []
    for key, title in m.get("screens") or [[k, k] for k in dom]:
        frag = dom[key]
        for old, new in m.get("dom_replace", []):
            frag = frag.replace(old, new)
        out.append(f'<h2 class="shot-title">{html.escape(title)}</h2><div class="frame">{frag}</div>')
    return "\n".join(out)


PAGE_CSS = """
.tb-head { position: sticky; top: 0; z-index: 400; display: flex; gap: 12px; align-items: center; padding: 10px 20px;
  background: var(--color-bg-surface, #fff); border-bottom: 1px solid var(--color-border-default, #ccc);
  color: var(--color-text-primary, #111); font: 13px/1.35 system-ui, sans-serif; }
.tb-head h1 { font-size: 15px; margin: 0; } .tb-head p { margin: 0; color: var(--color-text-secondary, #555); flex: 1; }
.tb-seg { display: inline-flex; }
.tb-seg button { font: inherit; padding: 4px 10px; border: 1px solid var(--color-border-default, #ccc); margin-left: -1px;
  background: var(--color-bg-control, #f4f4f4); color: inherit; cursor: pointer; }
.tb-seg button[aria-pressed="true"] { background: var(--color-action-primary, #2563eb); color: var(--color-text-on-action, #fff); }
.tb-body { padding: 16px 20px; display: flex; flex-direction: column; gap: 10px; background: var(--color-bg-canvas, #eee); }
.shot-title { font: 600 12px/1.35 system-ui, sans-serif; color: var(--color-text-secondary, #555); margin: 14px 0 0; }
.tb-note { color: var(--color-text-faint, #777); font: 11px/1.35 system-ui, sans-serif; }
"""


def page(title, name, why, search, note, token_css, app_css, body):
    t = html.escape(title)
    return f"""<!DOCTYPE html>
<html lang="en" data-theme="dark" data-density="comfortable">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>{t} theme: {html.escape(name)}</title>
<meta name="claude:search" content="{html.escape(search)}">
<style>{token_css}</style>
<style>{app_css}{PAGE_CSS}</style></head>
<body class="mock">
<div class="tb-head"><h1>{t} — {html.escape(name)}</h1><p>{html.escape(why)}</p>
  <span class="tb-seg" role="group" aria-label="Colour mode"><button type="button" aria-pressed="true" data-set="theme=dark">Dark</button><button type="button" aria-pressed="false" data-set="theme=light">Light</button></span>
  <span class="tb-seg" role="group" aria-label="Density"><button type="button" aria-pressed="false" data-set="density=compact">Compact</button><button type="button" aria-pressed="true" data-set="density=comfortable">Comfortable</button><button type="button" aria-pressed="false" data-set="density=spacious">Spacious</button></span>
</div>
<div class="tb-body">
<p class="tb-note">{html.escape(note)}</p>
{body}
</div>
<script>
document.querySelectorAll('[data-set]').forEach(b => b.addEventListener('click', () => {{
  const [k, v] = b.dataset.set.split('=');
  document.documentElement.dataset[k] = v;
  b.parentElement.querySelectorAll('button').forEach(x => x.setAttribute('aria-pressed', String(x === b)));
}}));
</script>
</body></html>"""


def build(cfg):
    """Returns {absolute path: text} for every mock page, the editor and the tokenised CSS."""
    m = cfg.section("mocks")
    title = m.get("title", "App")
    app_css = tokenized_css(cfg)
    body = screens_html(cfg) + (_read(cfg.p(m["gallery"])) if m.get("gallery") else "")
    out_dir = cfg.p(m.get("out_dir", os.path.join(cfg.home, "mocks")))
    files, sets = {}, {}
    if m.get("tokenized_css_out"):
        files[cfg.p(m["tokenized_css_out"])] = app_css
    for d in m.get("directions") or [{"name": t, "file": t, "layers": cfg.themes[t]} for t in cfg.themes]:
        tree = load_merged(cfg.theme_files(layers=d.get("layers", [])))
        why = d.get("why") or tree.get("$description", "")
        sets[d["name"]] = tree
        files[os.path.join(out_dir, f"{d['file']}.html")] = page(
            title, d["name"], why, m.get("search", f"Theme mock for {title}."), m.get("note", ""),
            to_css(flatten_modes(tree)), app_css, body)
    tpl = _read(os.path.join(ASSETS, "editor-template.html"))
    tpl = re.sub(r'(<script id="token-sets" type="application/json">).*?(</script>)',
                 lambda x: x.group(1) + "\n" + json.dumps(sets).replace("</", "<\\/") + "\n" + x.group(2), tpl, flags=re.S)
    tpl = re.sub(r'(<style id="preview-css">).*?(</style>)',
                 lambda x: x.group(1) + app_css + "\n" + m.get("editor_preview_css", "") + x.group(2), tpl, flags=re.S)
    tpl = re.sub(r'(<div id="preview">).*?(</div>\s*</main>)', lambda x: x.group(1) + body + "\n    " + x.group(2), tpl, flags=re.S)
    search = html.escape(m.get("editor_search", f"Interactive theme editor for {title}."))
    tpl = tpl.replace("<title>Theme editor</title>", f"<title>{html.escape(title)} theme editor</title>\n<meta name=\"claude:search\" content=\"{search}\">")
    tpl = tpl.replace(">Theme editor</h1>", f">{html.escape(title)} theme</h1>")
    files[cfg.p(m.get("editor_out", os.path.join(cfg.home, "editor.html")))] = tpl
    return files


def write(cfg):
    files = build(cfg)
    for path, text in files.items():
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
    return list(files)
