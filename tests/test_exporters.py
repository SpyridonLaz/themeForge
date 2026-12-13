import json
import os
import re
import unittest

import _util  # noqa: F401
from _util import FixtureCase
from themebuilder.exporters import EXPORTERS


def blocks(css):
    return {s.strip(): dict(re.findall(r"(--[\w-]+):\s*([^;]+);", b))
            for s, b in re.findall(r"([^{}]+)\{([^}]*)\}", re.sub(r"/\*.*?\*/", "", css, flags=re.S))}


class RuntimeExporterTests(FixtureCase):
    def setUp(self):
        super().setUp()
        out = EXPORTERS["runtime"](self.cfg)
        self.css, self.manifest = out["themes.css"], json.loads(out["themes.json"])
        self.blocks = blocks(self.css)
        self.ids = self.cfg.data["runtime"]["themes"]

    def test_returns_css_and_manifest_files(self):
        self.assertEqual(set(EXPORTERS["runtime"](self.cfg)), {"themes.css", "themes.json"})

    def test_one_base_block_per_theme(self):
        for tid in self.ids:
            with self.subTest(tid=tid):
                self.assertEqual(self.css.count(f':root[data-theme="{tid}"] {{'), 1)

    def test_no_block_for_themes_outside_runtime_list(self):
        self.assertNotIn('data-theme="crisp"]', self.css.replace('data-theme="crisp-indigo"', ""))

    def test_dark_block_has_only_differing_vars(self):
        for tid in self.ids:
            base = self.blocks[f':root[data-theme="{tid}"]']
            dark = self.blocks[f':root[data-theme="{tid}"][data-mode="dark"]']
            self.assertTrue(dark)
            for k, v in dark.items():
                self.assertIn(k, base)
                self.assertNotEqual(base[k], v, f"{tid} {k} equal to light")
            self.assertLess(len(dark), len(base) + 1)

    def test_density_blocks_have_only_differing_vars(self):
        for tid in self.ids:
            base = self.blocks[f':root[data-theme="{tid}"]']
            for dn in ("compact", "spacious"):
                blk = self.blocks.get(f':root[data-theme="{tid}"][data-density="{dn}"]', {})
                for k, v in blk.items():
                    self.assertNotEqual(base.get(k), v)

    def test_comfortable_density_has_no_block(self):
        self.assertNotIn('data-density="comfortable"', self.css)

    def test_base_block_uses_app_var_names(self):
        base = self.blocks[f':root[data-theme="{self.ids[0]}"]']
        self.assertIn("--bg", base)
        self.assertNotIn("--color-bg-canvas", base)

    def test_manifest_default_is_first_theme(self):
        self.assertEqual(self.manifest["default"], self.ids[0])

    def test_manifest_lists_themes_with_labels_and_swatches(self):
        self.assertEqual([t["id"] for t in self.manifest["themes"]], self.ids)
        t = self.manifest["themes"][0]
        self.assertEqual(t["label"], "Crisp Indigo")
        self.assertEqual(set(t["swatches"]), {"light", "dark"})
        self.assertEqual(len(t["swatches"]["light"]), 4)
        for sw in t["swatches"]["light"] + t["swatches"]["dark"]:
            self.assertRegex(sw, r"^#[0-9a-f]{3,8}$")

    def test_manifest_vars_cover_every_base_block_var(self):
        vs = set(self.manifest["vars"])
        for tid in self.ids:
            self.assertEqual(set(self.blocks[f':root[data-theme="{tid}"]']), vs)

    def test_manifest_modes_and_densities(self):
        self.assertEqual(self.manifest["modes"], ["light", "dark"])
        self.assertEqual(self.manifest["densities"], ["compact", "comfortable", "spacious"])
        self.assertEqual(self.manifest["version"], 1)

    def test_label_falls_back_to_id(self):
        del self.cfg.data["theme_labels"]
        m = json.loads(EXPORTERS["runtime"](self.cfg)["themes.json"])
        self.assertEqual(m["themes"][0]["label"], "crisp-indigo")

    def test_single_theme_argument(self):
        out = EXPORTERS["runtime"](self.cfg, "deep-teal")
        m = json.loads(out["themes.json"])
        self.assertEqual([t["id"] for t in m["themes"]], ["deep-teal"])
        self.assertEqual(m["default"], "deep-teal")

    def test_bad_theme_id_raises(self):
        self.cfg.data["themes"]["Bad_ID"] = []
        with self.assertRaisesRegex(ValueError, "runtime theme id"):
            EXPORTERS["runtime"](self.cfg, "Bad_ID")

    def test_theme_id_with_trailing_newline_is_rejected(self):
        self.cfg.data["themes"]["crisp\n"] = []
        with self.assertRaisesRegex(ValueError, "runtime theme id"):
            EXPORTERS["runtime"](self.cfg, "crisp\n")

    def test_bad_id_in_runtime_list_raises(self):
        self.cfg.data["runtime"]["themes"] = ["crisp", "UPPER"]
        with self.assertRaises(ValueError):
            EXPORTERS["runtime"](self.cfg)

    def test_unknown_theme_raises_config_error(self):
        from themebuilder.config import ConfigError
        with self.assertRaises(ConfigError):
            EXPORTERS["runtime"](self.cfg, "not-a-theme")

    def test_without_var_map_uses_token_names(self):
        del self.cfg.data["css"]["var_map"]
        out = EXPORTERS["runtime"](self.cfg, "slate")
        b = blocks(out["themes.css"])[':root[data-theme="slate"]']
        self.assertIn("--color-bg-canvas", b)
        self.assertIn("--color-bg-canvas", json.loads(out["themes.json"])["vars"])

    def test_deterministic(self):
        self.assertEqual(EXPORTERS["runtime"](self.cfg), EXPORTERS["runtime"](self.cfg))


class CssAndJsonExporterTests(FixtureCase):
    def test_css_exporter_output(self):
        out = EXPORTERS["css"](self.cfg, "crisp")
        self.assertEqual(list(out), ["crisp.tokens.css"])
        b = blocks(out["crisp.tokens.css"])
        self.assertIn(':root, [data-theme="light"]', b)
        self.assertIn("--color-bg-canvas", b[':root, [data-theme="light"]'])
        self.assertIn('[data-theme="dark"]', b)

    def test_css_exporter_defaults_to_default_theme(self):
        self.assertEqual(list(EXPORTERS["css"](self.cfg)), ["crisp-indigo.tokens.css"])

    def test_json_exporter_output(self):
        out = EXPORTERS["json"](self.cfg, "crisp")
        self.assertEqual(list(out), ["crisp.tokens.flat.json"])
        flat = json.loads(out["crisp.tokens.flat.json"])
        self.assertIn("light", flat)
        self.assertIn("dark", flat)
        self.assertIn("color.bg.canvas", flat["light"])
        self.assertTrue(out["crisp.tokens.flat.json"].endswith("\n"))

    def test_json_dark_only_has_changed_tokens(self):
        flat = json.loads(EXPORTERS["json"](self.cfg, "crisp")["crisp.tokens.flat.json"])
        for k, v in flat["dark"].items():
            self.assertNotEqual(flat["light"][k], v)

    def test_registry_names(self):
        self.assertEqual(set(EXPORTERS), {"css", "json", "runtime"})


if __name__ == "__main__":
    unittest.main()
