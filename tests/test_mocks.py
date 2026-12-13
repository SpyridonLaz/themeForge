import json
import os
import re
import unittest

import _util  # noqa: F401
from _util import FixtureCase
from themebuilder import mocks


class MocksBuildTests(FixtureCase):
    def setUp(self):
        super().setUp()
        self.files = mocks.build(self.cfg)
        self.m = self.cfg.data["mocks"]
        self.out_dir = self.cfg.p(self.m["out_dir"])

    def pages(self):
        return {p: t for p, t in self.files.items() if os.path.dirname(p) == self.out_dir and p.endswith(".html")}

    def test_one_page_per_configured_direction(self):
        want = {os.path.join(self.out_dir, d["file"] + ".html") for d in self.m["directions"]}
        self.assertEqual(set(self.pages()), want)

    def test_editor_and_tokenised_css_present(self):
        self.assertIn(self.cfg.p(self.m["editor_out"]), self.files)
        self.assertIn(self.cfg.p(self.m["tokenized_css_out"]), self.files)

    def test_file_count(self):
        self.assertEqual(len(self.files), len(self.m["directions"]) + 2)

    def test_page_is_html_with_title_and_screens(self):
        page = self.files[os.path.join(self.out_dir, "crisp.html")]
        self.assertTrue(page.startswith("<!DOCTYPE html>"))
        self.assertIn("GitForge theme: Crisp", page)
        for title in ("Projects overview", "Merge resolver"):
            self.assertIn(title, page)

    def test_dom_replace_applied(self):
        self.assertNotIn(' id="toasts"', self.files[os.path.join(self.out_dir, "crisp.html")])

    def test_page_embeds_direction_tokens(self):
        page = self.files[os.path.join(self.out_dir, "crisp.html")]
        self.assertIn("--color-bg-canvas", page)
        self.assertIn('[data-theme="dark"]', page)

    def test_directions_differ(self):
        a = self.files[os.path.join(self.out_dir, "crisp.html")]
        b = self.files[os.path.join(self.out_dir, "deep-teal.html")]
        self.assertNotEqual(a, b)

    def test_tokenised_css_strips_root_blocks_and_points_at_tokens(self):
        css = self.files[self.cfg.p(self.m["tokenized_css_out"])]
        self.assertTrue(css.startswith(":root {\n  --bg: var(--color-bg-canvas);"))
        self.assertEqual(css.count(":root.light"), 0)
        self.assertIn("var(--control-height-md)", css)

    def test_tokenised_css_has_no_crlf(self):
        self.assertNotIn("\r", self.files[self.cfg.p(self.m["tokenized_css_out"])])

    def editor(self):
        return self.files[self.cfg.p(self.m["editor_out"])]

    def token_sets(self):
        raw = re.search(r'<script id="token-sets" type="application/json">\n(.*?)\n</script>', self.editor(), re.S).group(1)
        return raw

    def test_editor_token_sets_is_json_with_every_direction(self):
        sets = json.loads(self.token_sets().replace("<\\/", "</"))
        self.assertEqual(list(sets), [d["name"] for d in self.m["directions"]])

    def test_editor_token_sets_escapes_script_close(self):
        self.assertNotIn("</", self.token_sets())

    def test_editor_escape_when_description_contains_script_close(self):
        p = os.path.join(self.root, "theme-builder", "tokens", "direction-crisp.tokens.json")
        with open(p, encoding="utf-8") as fh:
            d = json.load(fh)
        d["$description"] = "x </script><b>boo</b>"
        with open(p, "w", encoding="utf-8") as fh:
            json.dump(d, fh)
        ed = mocks.build(self.cfg)[self.cfg.p(self.m["editor_out"])]
        raw = re.search(r'<script id="token-sets" type="application/json">\n(.*?)\n</script>', ed, re.S).group(1)
        self.assertNotIn("</", raw)
        self.assertIn("<\\/script>", raw)
        self.assertIn("x </script>", json.loads(raw.replace("<\\/", "</"))["Crisp"]["$description"])

    def test_editor_title_and_search_meta(self):
        ed = self.editor()
        self.assertIn("<title>GitForge theme editor</title>", ed)
        self.assertIn('name="claude:search"', ed)
        self.assertIn(">GitForge theme</h1>", ed)

    def test_editor_preview_css_includes_tokenised_css_and_extra(self):
        ed = self.editor()
        style = re.search(r'<style id="preview-css">(.*?)</style>', ed, re.S).group(1)
        self.assertIn("--bg: var(--color-bg-canvas);", style)
        self.assertIn("--mock-zoom: .7", style)

    def test_editor_preview_contains_screens(self):
        self.assertIn("Merge resolver", self.editor())

    def test_default_directions_come_from_themes(self):
        del self.m["directions"]
        files = mocks.build(self.cfg)
        pages = [p for p in files if p.endswith(".html") and os.path.dirname(p) == self.out_dir]
        self.assertEqual(len(pages), len(self.cfg.themes))

    def test_missing_mocks_section_raises(self):
        from themebuilder.config import ConfigError
        del self.cfg.data["mocks"]
        with self.assertRaises(ConfigError):
            mocks.build(self.cfg)

    def test_deterministic(self):
        self.assertEqual(self.files, mocks.build(self.cfg))


class MocksWriteTests(FixtureCase):
    def test_write_creates_every_file(self):
        written = mocks.write(self.cfg)
        self.assertTrue(written)
        for p in written:
            self.assertTrue(os.path.isfile(p), p)
            with open(p, "rb") as fh:
                self.assertNotIn(b"\r", fh.read())


if __name__ == "__main__":
    unittest.main()
