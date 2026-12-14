"""Default output folders (mocks, editor, export) when the config sets no path of its own."""
import json
import os
import shutil

from test_cli import CliCase


class DefaultsMixin:
    LAYOUT = None  # set by subclass: "themeforge" or "root"

    def setUp(self):
        super().setUp()
        old = os.path.join(self.root, "theme-builder")
        if self.LAYOUT == "themeforge":
            self.home = os.path.join(self.root, "themeforge")
            shutil.move(old, self.home)
            cfgp = os.path.join(self.home, "theme.config.json")
        else:
            self.home = old  # root-level config: defaults fall back to <root>/theme-builder
            cfgp = os.path.join(self.root, "theme.config.json")
            shutil.move(os.path.join(old, "theme.config.json"), cfgp)
        with open(cfgp, encoding="utf-8") as fh:
            text = fh.read()
        if self.LAYOUT == "themeforge":
            text = text.replace("theme-builder/", "themeforge/")
        data = json.loads(text)
        for k in ("out_dir", "editor_out"):
            data["mocks"].pop(k)
        data["runtime"].pop("out_dir")
        data.pop("tokens_dir")  # default is <home>/tokens
        with open(cfgp, "w", encoding="utf-8") as fh:
            json.dump(data, fh)
        if self.LAYOUT == "themeforge":
            self.assertTrue(os.path.isdir(os.path.join(self.home, "tokens")))
        self.assertFalse(os.path.exists(os.path.join(self.root, "src", "renderer", "themes")))

    def assertFile(self, *parts):
        p = os.path.join(self.home, *parts)
        self.assertTrue(os.path.isfile(p), p)

    def test_mocks_default_into_home_mocks_and_home_editor(self):
        r = self.tb("mocks")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertFile("mocks", "crisp.html")
        self.assertFile("editor.html")

    def test_export_css_and_json_default_into_home_export(self):
        for fmt, name in (("css", "crisp.tokens.css"), ("json", "crisp.tokens.json")):
            with self.subTest(fmt=fmt):
                r = self.tb("export", fmt, "--theme", "crisp")
                self.assertEqual(r.returncode, 0, r.stderr)
                self.assertTrue(any(f.startswith("crisp") for f in os.listdir(os.path.join(self.home, "export"))))

    def test_export_runtime_defaults_into_home_export_without_runtime_out_dir(self):
        r = self.tb("export", "runtime")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(os.listdir(os.path.join(self.home, "export")))
        self.assertFalse(os.path.exists(os.path.join(self.root, "src", "renderer", "themes")))

    def test_export_runtime_honours_runtime_out_dir_when_set(self):
        cfgp = (os.path.join(self.home, "theme.config.json") if self.LAYOUT == "themeforge"
                else os.path.join(self.root, "theme.config.json"))
        with open(cfgp, encoding="utf-8") as fh:
            data = json.load(fh)
        data["runtime"]["out_dir"] = "out/rt"
        with open(cfgp, "w", encoding="utf-8") as fh:
            json.dump(data, fh)
        r = self.tb("export", "runtime")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(os.listdir(os.path.join(self.root, "out", "rt")))
        self.assertFalse(os.path.exists(os.path.join(self.home, "export")))

    def test_import_writes_into_home_tokens(self):
        src = self.write("exp.tokens.css", ":root { --color-text-primary: #111111; }\n")
        r = self.tb("import", src, "mine", "--theme", "crisp")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertFile("tokens", "mine.tokens.json")


class ThemeforgeHomeDefaults(DefaultsMixin, CliCase):
    LAYOUT = "themeforge"


class RootLevelConfigDefaults(DefaultsMixin, CliCase):
    LAYOUT = "root"
