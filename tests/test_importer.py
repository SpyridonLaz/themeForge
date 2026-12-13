"""Ported from the legacy GitForge import-export.test.js (behavioural specs for the importer)."""
import json
import os
import unittest

import _util  # noqa: F401
from _util import FixtureCase
from themebuilder import importer, tokens

THEME = "crisp"  # base_layers + direction-crisp + refine-crisp, as in the legacy suite


def leaves(node, pre=(), out=None):
    out = {} if out is None else out
    for k, v in node.items():
        if k.startswith("$") or not isinstance(v, dict):
            continue
        if "$value" in v:
            out[".".join([*pre, k])] = v
        leaves(v, (*pre, k), out)
    return out


def leaf(tree, path):
    n = tree
    for p in path.split("."):
        n = n[p]
    return n


def dark_of(node):
    return (node.get("$extensions") or {}).get("theme-builder", {}).get("modes", {}).get("dark")


class ImporterCase(FixtureCase):
    def setUp(self):
        super().setUp()
        self.n = 0
        self.base = self.vars_for(THEME)

    def vars_for(self, theme=None, layers=None):
        fl = tokens.flatten_modes(tokens.load_merged(self.cfg.theme_files(theme, layers)))
        light = fl["light"]
        dark = {**light, **fl["dark"]}
        return {"light": {tokens.css_name(k): str(v) for k, v in light.items()},
                "dark": {tokens.css_name(k): str(v) for k, v in dark.items()}}

    def export_css(self, light=None, dark=None, full=True, extra=""):
        L = {**self.base["light"], **(light or {})} if full else dict(light or {})
        D = {**self.base["dark"], **(dark or {})} if full else dict(dark or {})
        body = lambda o: "\n".join(f"  {k}: {v};" for k, v in o.items())
        return f'/* export */\n:root, [data-theme="light"] {{\n{body(L)}\n}}\n[data-theme="dark"] {{\n{body(D)}\n}}\n{extra}'

    def do_import(self, css, theme=THEME, layers=None, name=None, **kw):
        self.n += 1
        name = name or f"tmp{self.n}"
        src = self.write(f"{name}.tokens.css", css)
        out, changed, unknown, dropped = importer.import_export(self.cfg, src, name, theme, layers, **kw)
        with open(out, encoding="utf-8") as fh:
            tree = json.load(fh)
        return type("R", (), dict(out=out, changed=changed, unknown=unknown, dropped=dropped, tree=tree, name=name))

    def keys(self, r):
        return sorted(leaves(r.tree))


class ImportBasicTests(ImporterCase):
    def test_export_equal_to_base_writes_no_tokens(self):
        r = self.do_import(self.export_css())
        self.assertEqual(r.changed, [])
        self.assertEqual(self.keys(r), [])
        self.assertRegex(r.tree["$description"], r"imported from tmp\d+\.tokens\.css on top of baseline \+ structure \+ direction-crisp \+ refine-crisp")

    def test_only_differing_tokens_are_written(self):
        r = self.do_import(self.export_css(
            {"--color-text-primary": "#111111"},
            {"--color-text-primary": "#eeeeee", "--color-border-default": "#123456"}))
        self.assertEqual(self.keys(r), ["color.border.default", "color.text.primary"])

    def test_dark_value_stored_only_when_differs_from_light(self):
        r = self.do_import(self.export_css(
            {"--color-text-primary": "#111111", "--color-border-default": "#222222"},
            {"--color-text-primary": "#eeeeee", "--color-border-default": "#222222"}))
        t = leaf(r.tree, "color.text.primary")
        self.assertEqual(t["$value"], "#111111")
        self.assertEqual(dark_of(t), "#eeeeee")
        b = leaf(r.tree, "color.border.default")
        self.assertEqual(b["$value"], "#222222")
        self.assertNotIn("$extensions", b)

    def test_dark_only_change_keeps_light_and_stores_dark(self):
        r = self.do_import(self.export_css(dark={"--color-border-default": "#abcdef"}))
        b = leaf(r.tree, "color.border.default")
        self.assertEqual(b["$value"], self.base["light"]["--color-border-default"])
        self.assertEqual(dark_of(b), "#abcdef")

    def test_non_colour_tokens_imported_without_colours_flag(self):
        r = self.do_import(self.export_css({"--size-row": "30px"}, {"--size-row": "30px"}))
        self.assertEqual(leaf(r.tree, "size.row")["$value"], "30px")

    def test_colours_drops_non_colour_and_keeps_colour(self):
        v = {"--size-row": "30px", "--color-text-primary": "#111111"}
        r = self.do_import(self.export_css(v, v), colours=True)
        self.assertEqual(self.keys(r), ["color.text.primary"])

    def test_every_written_token_has_type(self):
        r = self.do_import(self.export_css(
            {"--color-text-primary": "#111111", "--size-row": "31px"},
            {"--color-text-primary": "#eeeeee", "--size-row": "31px"}))
        ls = leaves(r.tree)
        self.assertGreaterEqual(len(ls), 2)
        for k, v in ls.items():
            self.assertIsInstance(v["$type"], str, k)
        self.assertEqual(ls["color.text.primary"]["$type"], "color")
        self.assertEqual(ls["size.row"]["$type"], "dimension")

    def test_written_file_location_and_changed_report(self):
        r = self.do_import(self.export_css({"--color-text-primary": "#111111"}, {"--color-text-primary": "#111111"}))
        self.assertEqual(os.path.normcase(r.out), os.path.normcase(self.cfg.layer_file(r.name)))
        self.assertEqual(len(r.changed), 1)
        self.assertTrue(r.changed[0].startswith("color.text.primary:"))
        self.assertIn("#111111 / #111111", r.changed[0])


class ImportSkipKeepTests(ImporterCase):
    def test_skip_drops_prefix_and_exact_path_not_lookalikes(self):
        v = {"--color-bg-canvas": "#101010", "--color-bg-selected": "#20202020",
             "--color-border-default": "#303030", "--color-border": "#404040"}
        r = self.do_import(self.export_css(v, v), skip=["color.bg", "color.border.default"])
        keys = self.keys(r)
        self.assertFalse([k for k in keys if k.startswith("color.bg")], keys)
        self.assertNotIn("color.border.default", keys)

    def test_skip_matches_whole_path_segments_only(self):
        v = {"--color-bg-control": "#101010", "--color-bg-control-hover": "#202020"}
        r = self.do_import(self.export_css(v, v), skip=["color.bg.control"])
        keys = self.keys(r)
        self.assertNotIn("color.bg.control", keys)
        self.assertIn("color.bg.control-hover", keys)

    def test_keep_reincludes_one_skipped_token_only(self):
        v = {"--color-bg-canvas": "#101010", "--color-bg-selected": "#20202020"}
        r = self.do_import(self.export_css(v, v), skip=["color.bg"], keep=["color.bg.selected"])
        self.assertEqual(self.keys(r), ["color.bg.selected"])

    def test_indigo_command_shape(self):
        v = {"--color-bg-canvas": "#101010", "--color-bg-selected": "#20202020",
             "--size-row": "30px", "--color-text-primary": "#111111"}
        r = self.do_import(self.export_css(v, v), colours=True,
                           skip=["color.bg", "console.bg", "color.terminal"], keep=["color.bg.selected"])
        self.assertEqual(self.keys(r), ["color.bg.selected", "color.text.primary"])


class ImportParsingTests(ImporterCase):
    def test_unknown_vars_reported_not_written(self):
        r = self.do_import(self.export_css({"--not-a-token": "1px", "--color-text-primary": "#111111"},
                                           {"--also-fake": "red"}))
        self.assertIn("--not-a-token", r.unknown)
        self.assertIn("--also-fake", r.unknown)
        self.assertNotIn("not-a-token", json.dumps(r.tree))
        self.assertEqual(self.keys(r), ["color.text.primary"])

    def test_other_blocks_such_as_density_are_ignored(self):
        r = self.do_import(self.export_css(extra='[data-density="compact"] {\n  --size-row: 99px;\n  --color-text-primary: #010101;\n}\n'))
        self.assertEqual(self.keys(r), [])

    def test_partial_export_dark_falls_back_to_light(self):
        r = self.do_import(self.export_css({"--color-text-primary": "#111111"}, full=False))
        t = leaf(r.tree, "color.text.primary")
        self.assertEqual(t["$value"], "#111111")
        self.assertNotIn("$extensions", t)

    def test_css_comments_are_stripped(self):
        css = self.export_css(full=False)
        css = css.replace('[data-theme="dark"] {', '/* c { --color-text-primary: #000000; } */\n[data-theme="dark"] {')
        css = css.replace(':root, [data-theme="light"] {\n',
                          ':root, [data-theme="light"] {\n  /* --color-text-primary: #fafafa; */\n  --color-text-primary: #111111;\n')
        r = self.do_import(css)
        self.assertEqual(leaf(r.tree, "color.text.primary")["$value"], "#111111")

    def test_no_root_block_raises_clear_error(self):
        with self.assertRaisesRegex(ValueError, "no :root block"):
            self.do_import('[data-theme="dark"] {\n  --color-text-primary: #eeeeee;\n}\n', name="noroot")
        self.assertFalse(os.path.exists(self.cfg.layer_file("noroot")))

    def test_blocks_helper_strips_comments_and_reads_declarations(self):
        b = importer.blocks("/* x { --a: 1; } */ :root { --b: 2px; --c : red; } .z { --d: 3; }")
        self.assertEqual(b[":root"], {"--b": "2px", "--c": "red"})
        self.assertEqual(b[".z"], {"--d": "3"})
        self.assertEqual(len(b), 2)

    def test_is_colour(self):
        self.assertTrue(importer.is_colour("color.x", "anything"))
        self.assertTrue(importer.is_colour("button.bg", "#abc"))
        self.assertTrue(importer.is_colour("button.bg", "#aabbccdd"))
        self.assertFalse(importer.is_colour("size.row", "30px"))
        self.assertFalse(importer.is_colour("button.bg", "#ggg"))


class ImportRoundTripTests(ImporterCase):
    def test_round_trip_applies_export_values(self):
        light = {"--color-text-primary": "#111111", "--color-border-default": "#222222", "--size-row": "31px"}
        dark = {"--color-text-primary": "#eeeeee", "--color-border-default": "#222222", "--size-row": "31px",
                "--color-border-strong": "#778899"}
        r = self.do_import(self.export_css(light, dark), name="rt")
        merged = self.vars_for(layers=["direction-crisp", "refine-crisp", "rt"])
        for k, v in light.items():
            self.assertEqual(merged["light"][k], v, "light " + k)
        for k, v in dark.items():
            self.assertEqual(merged["dark"][k], v, "dark " + k)
        for k in ("--color-bg-canvas",):
            self.assertEqual(merged["light"][k], self.base["light"][k])
            self.assertEqual(merged["dark"][k], self.base["dark"][k])

    def test_reimport_on_top_of_own_layer_changes_nothing(self):
        self.do_import(self.export_css({"--color-text-primary": "#111111"}, {"--color-text-primary": "#eeeeee"}), name="first")
        merged = self.vars_for(layers=["direction-crisp", "refine-crisp", "first"])
        r = self.do_import(self.export_css(merged["light"], merged["dark"], full=False),
                           theme=None, layers=["direction-crisp", "refine-crisp", "first"], name="again")
        self.assertEqual(r.changed, [])

    def test_written_layer_passes_check(self):
        r = self.do_import(self.export_css(
            {"--color-action-primary": "#102030", "--button-primary-bg": "#aa0000"},
            {"--color-action-primary": "#405060", "--button-primary-bg": "#bb0000"}), name="chk")
        tree = tokens.load_merged(self.cfg.theme_files(layers=["direction-crisp", "refine-crisp", "chk"]))
        self.assertTrue(tokens.check(tree))


class ImportAliasTests(ImporterCase):
    def test_alias_equal_to_target_stays_out(self):
        l = {"--color-action-primary": "#102030", "--button-primary-bg": "#102030"}
        d = {"--color-action-primary": "#405060", "--button-primary-bg": "#405060"}
        r = self.do_import(self.export_css(l, d))
        self.assertEqual(self.keys(r), ["color.action.primary"])

    def test_alias_follows_through_a_chain(self):
        r = self.do_import(self.export_css(
            {"--color-status-warning": "#0a0b0c", "--color-graph-lane-1": "#0a0b0c"},
            {"--color-status-warning": "#0d0e0f", "--color-graph-lane-1": "#0d0e0f"}))
        self.assertEqual(self.keys(r), ["color.status.warning"])

    def test_alias_with_different_value_is_written(self):
        r = self.do_import(self.export_css(
            {"--color-action-primary": "#102030", "--button-primary-bg": "#aa0000"},
            {"--color-action-primary": "#405060", "--button-primary-bg": "#bb0000"}))
        self.assertEqual(self.keys(r), ["button.primary.bg", "color.action.primary"])
        b = leaf(r.tree, "button.primary.bg")
        self.assertEqual(b["$value"], "#aa0000")
        self.assertEqual(dark_of(b), "#bb0000")

    def test_alias_breaks_when_only_dark_differs(self):
        r = self.do_import(self.export_css(
            {"--color-action-primary": "#102030", "--button-primary-bg": "#102030"},
            {"--color-action-primary": "#405060", "--button-primary-bg": "#bb0000"}))
        self.assertIn("button.primary.bg", self.keys(r))

    def test_alias_whose_target_is_skipped_is_written(self):
        l = {"--color-action-primary": "#102030", "--button-primary-bg": "#102030"}
        r = self.do_import(self.export_css(l, l), skip=["color.action"])
        keys = self.keys(r)
        self.assertNotIn("color.action.primary", keys)
        self.assertIn("button.primary.bg", keys)

    def test_colours_keeps_non_color_namespace_hex_token(self):
        r = self.do_import(self.export_css(
            {"--button-primary-bg": "#aa0000", "--size-row": "31px"},
            {"--button-primary-bg": "#bb0000", "--size-row": "31px"}), colours=True)
        self.assertEqual(self.keys(r), ["button.primary.bg"])

    def test_colours_reports_dropped_colour_typed_non_hex_token(self):
        # a colour-typed token whose exported value is not a hex colour is dropped and reported
        cand = [p for p, (tok, typ) in tokens.tokens_index(
            tokens.load_merged(self.cfg.theme_files(THEME))).items()
            if typ == "color" and not p.startswith("color.")]
        # pick any colour-typed token outside color.*; with a non-hex value it must be reported
        if not cand:
            self.skipTest("fixture has no colour-typed token outside color.*")
        p = cand[0]
        var = tokens.css_name(p)
        r = self.do_import(self.export_css({var: "rgb(1, 2, 3)"}, {var: "rgb(1, 2, 3)"}), colours=True)
        self.assertTrue(any(d.startswith(p + " ") for d in r.dropped), r.dropped)
        self.assertNotIn(p, self.keys(r))


class ImportNameRuleTests(ImporterCase):
    def attempt(self, name, theme=THEME, **kw):
        src = self.write("bad.tokens.css", self.export_css({"--color-text-primary": "#111111"}))
        return importer.import_export(self.cfg, src, name, theme, **kw)

    def test_rejects_names_in_use_and_malformed_names(self):
        before = sorted(os.listdir(self.cfg.tokens_dir))
        for bad in ["direction-crisp", "refine-crisp", "baseline", "structure", "../evil", "a/b",
                    "Upper", "-x", "a b", "", "direction-new", "direction-"]:
            with self.subTest(name=bad):
                with self.assertRaisesRegex(ValueError, "bad layer name"):
                    self.attempt(bad)
        self.assertEqual(sorted(os.listdir(self.cfg.tokens_dir)), before)
        self.assertFalse(os.path.exists(os.path.join(self.root, "evil.tokens.json")))

    def test_accepts_clean_names(self):
        for ok in ["mine", "a1", "0abc", "my-theme-2"]:
            with self.subTest(name=ok):
                self.attempt(ok)
                self.assertTrue(os.path.isfile(self.cfg.layer_file(ok)))

    def test_layer_of_another_theme_not_in_use_is_allowed_name(self):
        # deep-teal is a theme id, not a layer; "direction-deep-teal" is a layer but starts with direction-
        self.attempt("deep-teal")

    def test_name_equal_to_explicit_layer_rejected(self):
        with self.assertRaisesRegex(ValueError, "bad layer name"):
            self.attempt("refine-crisp", theme=None, layers=["crisp-x", "refine-crisp"])

    def test_name_used_by_any_theme_is_rejected_even_if_not_in_this_theme(self):
        # indigo belongs to crisp-indigo, not to 'crisp': importing over it would overwrite that theme
        path = self.cfg.layer_file("indigo")
        with open(path, "rb") as fh:
            before = fh.read()
        with self.assertRaisesRegex(ValueError, "used by a theme"):
            self.attempt("indigo")
        with self.assertRaisesRegex(ValueError, "used by a theme"):
            self.attempt("indigo", force=True)
        with open(path, "rb") as fh:
            self.assertEqual(fh.read(), before, "layer file untouched")

    def test_name_used_by_other_theme_with_explicit_layers_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "used by a theme"):
            self.attempt("indigo", theme=None, layers=["direction-crisp"])

    def test_existing_unused_layer_file_needs_force(self):
        self.attempt("mine")
        path = self.cfg.layer_file("mine")
        with open(path, "rb") as fh:
            first = fh.read()
        with self.assertRaisesRegex(ValueError, "exists; pass --force"):
            self.attempt("mine")
        with open(path, "rb") as fh:
            self.assertEqual(fh.read(), first, "refused import does not touch the file")

    def test_force_overwrites_existing_unused_layer_file(self):
        self.attempt("mine")
        src = self.write("second.tokens.css", self.export_css({"--color-text-primary": "#222222"}))
        out, changed, _u, _d = importer.import_export(self.cfg, src, "mine", THEME, force=True)
        with open(out, encoding="utf-8") as fh:
            self.assertEqual(json.load(fh)["color"]["text"]["primary"]["$value"], "#222222")

    def test_force_does_not_bypass_name_rules(self):
        for bad in ["baseline", "direction-x", "refine-crisp", "Upper"]:
            with self.subTest(name=bad):
                with self.assertRaisesRegex(ValueError, "bad layer name"):
                    self.attempt(bad, force=True)

    def test_new_name_with_force_is_fine(self):
        self.attempt("fresh", force=True)
        self.assertTrue(os.path.isfile(self.cfg.layer_file("fresh")))

    def test_name_in_use_by_default_theme_rejected(self):
        with self.assertRaisesRegex(ValueError, "bad layer name"):
            self.attempt("indigo", theme="crisp-indigo")

    def test_base_layer_name_always_rejected_even_with_explicit_layers(self):
        with self.assertRaisesRegex(ValueError, "bad layer name"):
            self.attempt("baseline", theme=None, layers=[])


if __name__ == "__main__":
    unittest.main()
