import copy
import os
import unittest

import _util
from _util import FixtureCase
from themebuilder import apply

EXPECTED = os.path.join(_util.FIXTURE, "expected", "styles.css")


class GoldenTests(FixtureCase):
    def test_build_equals_expected_bytes(self):
        with open(EXPECTED, "rb") as fh:
            expected = fh.read()
        self.assertEqual(apply.build(self.cfg).encode("utf-8"), expected)

    def test_config_discovered_inside_fixture_uses_fixture_root(self):
        self.assertEqual(os.path.normcase(self.cfg.root), os.path.normcase(self.root))

    def test_verify_true_when_output_matches(self):
        apply.write(self.cfg)
        self.assertTrue(apply.verify(self.cfg))

    def test_verify_false_after_editing_output(self):
        apply.write(self.cfg)
        p = apply.out_path(self.cfg)
        with open(p, "a", encoding="utf-8") as fh:
            fh.write("/* hand edit */\n")
        self.assertFalse(apply.verify(self.cfg))

    def test_verify_ignores_crlf_in_output(self):
        css = apply.write(self.cfg)
        with open(apply.out_path(self.cfg), "wb") as fh:
            fh.write(css.replace("\n", "\r\n").encode("utf-8"))
        self.assertTrue(apply.verify(self.cfg))

    def test_write_is_deterministic(self):
        apply.write(self.cfg)
        first = self.read("src/renderer/styles.css")
        apply.write(self.cfg)
        self.assertEqual(first, self.read("src/renderer/styles.css"))

    def test_write_uses_lf_only(self):
        apply.write(self.cfg)
        self.assertNotIn(b"\r", self.read("src/renderer/styles.css"))

    def test_write_returns_built_text(self):
        css = apply.write(self.cfg)
        self.assertEqual(css.encode("utf-8"), self.read("src/renderer/styles.css"))

    def test_crlf_base_file_gives_same_output(self):
        want = apply.build(self.cfg)
        base = self.read("theme-builder/base.css").replace(b"\r\n", b"\n")
        self.write("theme-builder/base.css", base.replace(b"\n", b"\r\n"))
        self.assertEqual(apply.build(self.cfg), want)

    def test_build_does_not_read_generated_output(self):
        want = apply.build(self.cfg)
        self.write("src/renderer/styles.css", "garbage")
        self.assertEqual(apply.build(self.cfg), want)

    def test_other_theme_changes_output(self):
        self.assertNotEqual(apply.build(self.cfg, "deep-teal"), apply.build(self.cfg))

    def test_explicit_empty_layers_builds_base_only(self):
        css = apply.build(self.cfg, layers=[])
        self.assertTrue(css.startswith("/* GitForge"))
        self.assertNotEqual(css, apply.build(self.cfg))

    def test_header_uses_theme_label_placeholder(self):
        self.cfg.data["css"]["header"] = "/* T={theme} */"
        self.assertTrue(apply.build(self.cfg, "deep-teal").startswith("/* T="))
        self.assertNotIn("{theme}", apply.build(self.cfg).split("\n")[0])

    def _root_block(self, css, sel=":root"):
        import re
        m = re.search(r"(?m)^" + re.escape(sel) + r" \{\n(.*?)\n\}\n", css, re.S)
        self.assertIsNotNone(m, sel)
        return m.group(1)

    def _decls(self, block):
        import re
        return dict(re.findall(r"^\s+(--[\w-]+):\s*(.*);$", block, re.M))

    def test_default_mode_light_writes_light_in_root(self):
        from themebuilder.tokens import flatten_modes, load_merged
        self.cfg.data["css"]["default_mode"] = "light"
        css = apply.build(self.cfg)
        self.assertIn("  /* light */", css)
        root = self._decls(self._root_block(css))
        fl = flatten_modes(load_merged(self.cfg.theme_files(None)))
        var_map = self.cfg.section("css")["var_map"]
        # the canvas colour in :root is the light value, not the dark one
        self.assertEqual(root["--bg"].lower(), str(fl["light"]["color.bg.canvas"]).lower())
        self.assertNotEqual(str(fl["light"]["color.bg.canvas"]).lower(), str(fl["dark"]["color.bg.canvas"]).lower())
        self.assertIn("--bg", var_map)

    def test_default_mode_dark_writes_dark_values_in_root_and_light_diff_in_light_block(self):
        from themebuilder.tokens import flatten_modes, load_merged
        css_cfg = self.cfg.data["css"]
        css_cfg["default_mode"] = "dark"
        css_cfg["extra_tokens"] = [*css_cfg["extra_tokens"], "button.primary.bg"]
        css = apply.build(self.cfg)
        fl = flatten_modes(load_merged(self.cfg.theme_files(None)))
        light_v = str(fl["light"]["button.primary.bg"]).lower()
        dark_v = str(fl["dark"]["button.primary.bg"]).lower()
        self.assertNotEqual(light_v, dark_v)
        root = self._decls(self._root_block(css))
        light_block = self._decls(self._root_block(css, ":root.light"))
        self.assertEqual(root["--button-primary-bg"].lower(), dark_v)
        self.assertEqual(light_block["--button-primary-bg"].lower(), light_v)
        # the block for the default mode lists only differences: a token equal in both modes is absent
        self.assertNotIn("--border-width", light_block)
        self.assertIn("  /* dark */", css)

    def test_default_mode_dark_root_holds_dark_canvas(self):
        from themebuilder.tokens import flatten_modes, load_merged
        css = apply.build(self.cfg)  # fixture default is dark
        fl = flatten_modes(load_merged(self.cfg.theme_files(None)))
        self.assertEqual(self._decls(self._root_block(css))["--bg"].lower(), str(fl["dark"]["color.bg.canvas"]).lower())


class BlockStripTests(FixtureCase):
    BASE = "theme-builder/base.css"

    def build_with(self, base_css, root_selector=":root", modes=None):
        self.write(self.BASE, base_css)
        c = self.cfg.data["css"]
        c["root_selector"] = root_selector
        c["modes"] = {} if modes is None else modes
        c["rewrite"] = []
        c["append"] = []
        return apply.build(self.cfg)

    def test_root_selector_body_does_not_touch_tbody(self):
        css = self.build_with("tbody { margin: 0; }\nbody { color: red; }\n.keep { top: 1px; }\n", "body")
        self.assertIn("tbody { margin: 0; }", css)
        self.assertNotIn("color: red", css)
        self.assertIn(".keep { top: 1px; }", css)

    def test_selector_match_is_anchored_at_line_start(self):
        css = self.build_with(".a body { color: red; }\nbody { color: blue; }\n", "body")
        self.assertIn(".a body { color: red; }", css)
        self.assertNotIn("color: blue", css)

    def test_one_line_root_block_is_stripped_and_next_rule_kept(self):
        css = self.build_with(":root { --a: 1; }\n.keep { top: 1px; }\n")
        self.assertNotIn("--a: 1", css)
        self.assertIn(".keep { top: 1px; }", css)

    def test_strip_stops_at_first_closing_brace(self):
        css = self.build_with(":root {\n  --a: 1;\n}\n.keep { top: 1px; }\n.also { left: 2px; }\n")
        self.assertIn(".keep { top: 1px; }", css)
        self.assertIn(".also { left: 2px; }", css)

    def test_only_first_matching_block_is_stripped(self):
        css = self.build_with(":root { --a: 1; }\n:root { --b: 2; }\n")
        self.assertNotIn("--a: 1", css)
        self.assertIn("--b: 2", css)

    def test_golden_unchanged_by_anchored_strip(self):
        with open(EXPECTED, "rb") as fh:
            self.assertEqual(apply.build(self.cfg).encode("utf-8"), fh.read())


class ApplyErrorTests(FixtureCase):
    def test_unknown_theme(self):
        from themebuilder.config import ConfigError
        with self.assertRaisesRegex(ConfigError, "unknown theme"):
            apply.build(self.cfg, "nope")

    def test_missing_layer_file(self):
        os.remove(os.path.join(self.root, "theme-builder", "tokens", "indigo.tokens.json"))
        from themebuilder.config import ConfigError
        with self.assertRaisesRegex(ConfigError, "missing token file"):
            apply.build(self.cfg)

    def test_var_map_pointing_at_missing_token(self):
        self.cfg.data["css"]["var_map"]["--zz"] = "color-does-not-exist"
        with self.assertRaisesRegex(apply.ApplyError, "no token --color-does-not-exist"):
            apply.build(self.cfg)

    def test_extra_tokens_missing_token(self):
        self.cfg.data["css"]["extra_tokens"].append("no.such.token")
        with self.assertRaisesRegex(apply.ApplyError, "extra_tokens"):
            apply.build(self.cfg)

    def test_bad_default_mode(self):
        self.cfg.data["css"]["default_mode"] = "sepia"
        with self.assertRaisesRegex(apply.ApplyError, "default_mode"):
            apply.build(self.cfg)

    def test_unknown_mode_in_modes_section(self):
        self.cfg.data["css"]["modes"] = {"sepia": ":root.sepia"}
        with self.assertRaisesRegex(apply.ApplyError, "unknown mode"):
            apply.build(self.cfg)

    def test_leftover_color_var_raises(self):
        self.cfg.data["css"]["append"] = [{"text": ".x { color: var(--color-bogus-thing); }\n", "short_vars": False}]
        with self.assertRaisesRegex(apply.ApplyError, "color-bogus-thing"):
            apply.build(self.cfg)

    def test_forbid_unresolved_can_be_disabled(self):
        self.cfg.data["css"]["append"] = [{"text": ".x { color: var(--color-bogus-thing); }\n", "short_vars": False}]
        self.cfg.data["css"]["forbid_unresolved"] = []
        self.assertIn("var(--color-bogus-thing)", apply.build(self.cfg))

    def test_append_short_vars_rewrites_token_vars_to_app_vars(self):
        self.cfg.data["css"]["append"] = [{"text": ".x { color: var(--color-text-primary); }\n"}]
        self.assertIn(".x { color: var(--tx); }", apply.build(self.cfg))

    def test_missing_base_file_raises_oserror(self):
        os.remove(os.path.join(self.root, "theme-builder", "base.css"))
        with self.assertRaises(OSError):
            apply.build(self.cfg)


if __name__ == "__main__":
    unittest.main()
