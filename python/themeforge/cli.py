"""themeforge - ThemeForge command line.

Project commands read themeforge/theme.config.json, or the older
theme-builder/theme.config.json, found from the current folder upwards (or --config). Standalone commands (tokens, audit, baseline, contrast) work on
plain files and need no config.
"""
import argparse
import json
import os
import sys
import tempfile

from . import __version__, apply, contrast, directions, extract, importer, mocks, tokens, baseline
from .config import ConfigError, find_config
from .exporters import EXPORTERS

PASSTHROUGH = {
    "tokens": (tokens.main, "merge, validate and export token files (see themeforge tokens --help)"),
    "audit": (extract.main, "scan a project for colours, sizes, fonts, radii, shadows"),
    "baseline": (baseline.main, "build baseline tokens from a role map: themeforge baseline roles.json out.tokens.json"),
    "contrast": (contrast.main, "WCAG contrast for a colour pair or a token file"),
}


def _cfg(a):
    return find_config(a.config)


def cmd_apply(a):
    cfg = _cfg(a)
    css = apply.write(cfg, a.theme, a.layers)
    print(f"wrote {os.path.relpath(apply.out_path(cfg))}: {css.count(chr(10))} lines")


def cmd_verify(a):
    cfg = _cfg(a)
    if apply.verify(cfg, a.theme, a.layers):
        print(f"{os.path.relpath(apply.out_path(cfg))} is up to date")
        return 0
    print(f"{os.path.relpath(apply.out_path(cfg))} differs from a fresh build: run themeforge apply", file=sys.stderr)
    return 1


def cmd_check(a):
    cfg = _cfg(a)
    themes = [a.theme] if a.theme else list(cfg.themes)
    bad = 0
    for t in themes:
        tree = tokens.load_merged(cfg.theme_files(t))
        print(f"== {t}")
        if not tokens.check(tree):
            bad += 1
        if a.no_contrast:
            continue
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "merged.tokens.json")
            with open(p, "w", encoding="utf-8") as fh:
                json.dump(tree, fh)
            for mode in ("light", "dark"):
                fails = contrast.main(["--tokens", p, "--mode", mode]) if a.verbose else _quiet(contrast.main, ["--tokens", p, "--mode", mode])
                print(f"   contrast {mode}: {fails} failure(s)")
                bad += bool(fails) and a.strict
    return 1 if bad else 0


def _quiet(fn, argv):
    import contextlib
    import io
    with contextlib.redirect_stdout(io.StringIO()):
        return fn(argv)


def cmd_directions(a):
    cfg = _cfg(a)
    spec = a.spec or os.path.join(cfg.tokens_dir, "directions.json")
    with open(spec, encoding="utf-8") as fh:
        written = directions.write(json.load(fh), cfg.tokens_dir)
    print("wrote", ", ".join(written))


def cmd_mocks(a):
    cfg = _cfg(a)
    for p in mocks.write(cfg):
        print("wrote", os.path.relpath(p))


def cmd_import(a):
    cfg = _cfg(a)
    out, changed, unknown, dropped = importer.import_export(cfg, a.export, a.name, a.theme, a.layers, a.colours, a.skip, a.keep, a.force)
    print(f"wrote {os.path.relpath(out)}: {len(changed)} tokens changed")
    print("\n".join(changed))
    if unknown:
        print("ignored (no such token):", " ".join(unknown))
    if dropped:
        print("not imported by --colours (colour tokens whose value is not a hex colour):", "; ".join(dropped))


def cmd_export(a):
    cfg = _cfg(a)
    if a.format not in EXPORTERS:
        print(f"unknown format {a.format!r}; available: {', '.join(EXPORTERS)}", file=sys.stderr)
        return 2
    out_dir = cfg.p(a.out) if a.out else cfg.p(
        (cfg.data.get("runtime") or {}).get("out_dir", os.path.join(cfg.home, "export")) if a.format == "runtime" else os.path.join(cfg.home, "export"))
    os.makedirs(out_dir, exist_ok=True)
    for name, text in EXPORTERS[a.format](cfg, a.theme).items():
        p = os.path.join(out_dir, name)
        with open(p, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
        print("wrote", os.path.relpath(p))


def build_parser():
    ap = argparse.ArgumentParser(prog="themeforge", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--version", action="version", version=f"themeforge {__version__}")
    sub = ap.add_subparsers(dest="cmd", metavar="<command>")
    for name, (_, help_) in PASSTHROUGH.items():
        sub.add_parser(name, help=help_, add_help=False)

    def proj(name, fn, help_, theme=True):
        p = sub.add_parser(name, help=help_)
        p.add_argument("--config", help="path to theme.config.json")
        if theme:
            p.add_argument("--theme", help="theme id from the config (default: default_theme)")
            p.add_argument("--layers", nargs="+", help="explicit layers instead of a theme (base_layers still apply)")
        p.set_defaults(fn=fn)
        return p

    proj("apply", cmd_apply, "write the app stylesheet for a theme")
    proj("verify", cmd_verify, "exit 1 if the app stylesheet differs from a fresh build")
    p = proj("check", cmd_check, "validate every theme and report contrast", theme=False)
    p.add_argument("--theme")
    p.add_argument("--strict", action="store_true", help="also fail on contrast failures")
    p.add_argument("--no-contrast", action="store_true")
    p.add_argument("-v", "--verbose", action="store_true", help="list every contrast pair")
    p = proj("directions", cmd_directions, "generate direction layers from a spec", theme=False)
    p.add_argument("spec", nargs="?", help="default: <tokens_dir>/directions.json")
    proj("mocks", cmd_mocks, "build mock pages and the theme editor", theme=False)
    p = proj("import", cmd_import, "turn an editor export (*.tokens.css) into a token layer")
    p.add_argument("export")
    p.add_argument("name")
    p.add_argument("--colours", "--colors", action="store_true", help="colour tokens only")
    p.add_argument("--skip", action="append", default=[], help="token path prefix left at the base value")
    p.add_argument("--keep", action="append", default=[], help="bring one skipped token back")
    p.add_argument("--force", action="store_true", help="overwrite an existing layer file that no theme uses")
    p = proj("export", cmd_export, "export a theme: " + ", ".join(EXPORTERS))
    p.add_argument("format")
    p.add_argument("--out", help="output folder (project-relative)")
    return ap


def _owns_console():
    """True when this process is alone on its console (started by double-click or a
    launcher), False when it was started from a terminal or a script."""
    if os.name != "nt":
        return False
    try:
        import ctypes
        return ctypes.windll.kernel32.GetConsoleProcessList((ctypes.c_uint32 * 2)(), 2) == 1
    except Exception:
        return False


def _double_clicked(ap):
    """Packaged exe started without arguments (e.g. OPEN in App Suite Launcher): explain, then wait."""
    exe_dir = os.path.dirname(sys.executable)
    ap.print_help()
    print(f"""
ThemeForge {__version__} is a command-line tool. Run it from a terminal inside an app's folder, e.g.

  themeforge audit . --out themeforge/audit.json
  themeforge apply

To call it from anywhere, add this folder to your PATH:
  {exe_dir}
Also in this folder: runtime/ (JS theme switcher for apps) and skill/ (the Claude skill).
""")
    if not _owns_console():
        return
    try:
        input("Press Enter to close.")
    except EOFError:
        pass


def main(argv=None):
    argv = sys.argv[1:] if argv is None else list(argv)
    if argv and argv[0] in PASSTHROUGH:
        fn = PASSTHROUGH[argv[0]][0]
        sys.argv = [f"themeforge {argv[0]}"] + argv[1:]
        r = fn(argv[1:])
        sys.exit(1 if isinstance(r, int) and r else 0)
    ap = build_parser()
    if not argv and getattr(sys, "frozen", False):
        _double_clicked(ap)
        return
    a = ap.parse_args(argv)
    if not getattr(a, "fn", None):
        ap.print_help()
        sys.exit(2)
    try:
        r = a.fn(a)
    except (ConfigError, apply.ApplyError, ValueError, KeyError, OSError) as e:
        print(f"themeforge {a.cmd}: {e}", file=sys.stderr)
        sys.exit(1)
    sys.exit(r or 0)
