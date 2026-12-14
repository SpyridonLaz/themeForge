import json
import os
import tempfile
import unittest

import _util  # noqa: F401
from themeforge import config
from themeforge.config import Config, ConfigError, find_config


class FindConfigTests(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.addCleanup(self._td.cleanup)
        self.d = os.path.realpath(self._td.name)

    def mk(self, rel, data="{}"):
        p = os.path.join(self.d, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as fh:
            fh.write(data if isinstance(data, str) else json.dumps(data))
        return p

    def test_walks_up_to_theme_builder_config(self):
        p = self.mk("theme-builder/theme.config.json")
        deep = os.path.join(self.d, "a", "b", "c")
        os.makedirs(deep)
        self.assertEqual(find_config(start=deep).path, os.path.abspath(p))

    def test_walks_up_to_themeforge_config(self):
        p = self.mk("themeforge/theme.config.json")
        deep = os.path.join(self.d, "a", "b")
        os.makedirs(deep)
        self.assertEqual(find_config(start=deep).path, os.path.abspath(p))

    def test_themeforge_folder_preferred_over_theme_builder_in_same_dir(self):
        self.mk("theme-builder/theme.config.json")
        p = self.mk("themeforge/theme.config.json")
        self.mk("theme.config.json")
        self.assertEqual(find_config(start=self.d).path, os.path.abspath(p))

    def test_theme_builder_still_found_when_no_themeforge_folder(self):
        p = self.mk("theme-builder/theme.config.json")
        self.assertEqual(find_config(start=self.d).path, os.path.abspath(p))

    def test_candidate_order(self):
        self.assertEqual(config.CANDIDATES, (
            os.path.join("themeforge", "theme.config.json"),
            os.path.join("theme-builder", "theme.config.json"),
            "theme.config.json"))

    def test_nearer_theme_builder_beats_farther_themeforge(self):
        self.mk("themeforge/theme.config.json")
        near = self.mk("sub/theme-builder/theme.config.json")
        self.assertEqual(find_config(start=os.path.join(self.d, "sub")).path, os.path.abspath(near))

    def test_finds_plain_theme_config_at_project_root(self):
        p = self.mk("theme.config.json")
        self.assertEqual(find_config(start=self.d).path, os.path.abspath(p))

    def test_nearest_config_wins(self):
        self.mk("theme.config.json")
        inner = self.mk("sub/theme.config.json")
        self.assertEqual(find_config(start=os.path.join(self.d, "sub")).path, os.path.abspath(inner))

    def test_theme_builder_folder_preferred_over_root_file_in_same_dir(self):
        self.mk("theme.config.json")
        p = self.mk("theme-builder/theme.config.json")
        self.assertEqual(find_config(start=self.d).path, os.path.abspath(p))

    def test_uses_cwd_when_no_start(self):
        p = self.mk("theme.config.json")
        old = os.getcwd()
        os.chdir(self.d)
        try:
            self.assertEqual(os.path.realpath(find_config().path), os.path.realpath(p))
        finally:
            os.chdir(old)

    def test_nothing_found_raises(self):
        # the temp dir has no config; parents are assumed not to hold one
        deep = os.path.join(self.d, "x")
        os.makedirs(deep)
        probe = deep
        up = probe
        while True:
            for c in config.CANDIDATES:
                if os.path.isfile(os.path.join(up, c)):
                    self.skipTest("a parent of the temp dir holds a config")
            if os.path.dirname(up) == up:
                break
            up = os.path.dirname(up)
        with self.assertRaisesRegex(ConfigError, "no theme-builder/theme.config.json or themeforge/theme.config.json"):
            find_config(start=deep)

    def test_explicit_missing_path(self):
        with self.assertRaisesRegex(ConfigError, "config not found"):
            find_config(os.path.join(self.d, "missing.json"))

    def test_explicit_path_is_used(self):
        p = self.mk("elsewhere/my.json", {"themes": {"a": []}})
        self.assertEqual(find_config(p).data["themes"], {"a": []})

    def test_invalid_json(self):
        p = self.mk("theme.config.json", "{not json")
        with self.assertRaisesRegex(ConfigError, "invalid JSON"):
            find_config(p)

    def test_top_level_must_be_object(self):
        p = self.mk("theme.config.json", "[1, 2]")
        with self.assertRaisesRegex(ConfigError, "top level must be an object"):
            find_config(p)


class RootResolutionTests(unittest.TestCase):
    def test_default_root_is_parent_when_folder_named_theme_builder(self):
        c = Config(os.path.join(os.sep, "proj", "theme-builder", "theme.config.json"), {})
        self.assertEqual(os.path.normcase(c.root), os.path.normcase(os.path.abspath(os.path.join(os.sep, "proj"))))

    def test_default_root_is_parent_when_folder_named_themeforge(self):
        c = Config(os.path.join(os.sep, "proj", "themeforge", "theme.config.json"), {})
        self.assertEqual(os.path.normcase(c.root), os.path.normcase(os.path.abspath(os.path.join(os.sep, "proj"))))

    def test_explicit_root_overrides_themeforge_default(self):
        c = Config(os.path.join(os.sep, "proj", "themeforge", "theme.config.json"), {"root": "."})
        self.assertEqual(os.path.normcase(c.root), os.path.normcase(os.path.abspath(os.path.join(os.sep, "proj", "themeforge"))))

    def test_default_root_is_config_dir_otherwise(self):
        c = Config(os.path.join(os.sep, "proj", "theme.config.json"), {})
        self.assertEqual(os.path.normcase(c.root), os.path.normcase(os.path.abspath(os.path.join(os.sep, "proj"))))

    def test_explicit_root_is_relative_to_config_dir(self):
        c = Config(os.path.join(os.sep, "proj", "cfg", "theme.config.json"), {"root": "../app"})
        self.assertEqual(os.path.normcase(c.root), os.path.normcase(os.path.abspath(os.path.join(os.sep, "proj", "app"))))

    def test_explicit_root_overrides_theme_builder_default(self):
        c = Config(os.path.join(os.sep, "proj", "theme-builder", "theme.config.json"), {"root": "."})
        self.assertEqual(os.path.normcase(c.root), os.path.normcase(os.path.abspath(os.path.join(os.sep, "proj", "theme-builder"))))

    def test_p_resolves_relative_and_keeps_absolute(self):
        c = Config(os.path.join(os.sep, "proj", "theme.config.json"), {})
        ab = os.path.abspath(os.path.join(os.sep, "x", "y"))
        self.assertEqual(c.p(ab), ab)
        self.assertEqual(c.p("a/b"), os.path.normpath(os.path.join(c.root, "a", "b")))


class HomeTests(unittest.TestCase):
    def norm(self, p):
        return os.path.normcase(os.path.abspath(p))

    def test_home_is_the_config_folder(self):
        for folder in ("themeforge", "theme-builder", "ThemeForge", "Theme-Builder"):
            with self.subTest(folder=folder):
                c = Config(os.path.join(os.sep, "proj", folder, "theme.config.json"), {})
                self.assertEqual(self.norm(c.home), self.norm(os.path.join(os.sep, "proj", folder)))
                self.assertEqual(self.norm(c.root), self.norm(os.path.join(os.sep, "proj")))

    def test_home_of_a_config_in_another_folder_is_theme_builder_under_it(self):
        c = Config(os.path.join(os.sep, "proj", "custom", "theme.config.json"), {})
        self.assertEqual(self.norm(c.home), self.norm(os.path.join(os.sep, "proj", "custom", "theme-builder")))
        self.assertEqual(self.norm(c.root), self.norm(os.path.join(os.sep, "proj", "custom")))

    def test_home_is_theme_builder_under_the_folder_for_a_root_level_config(self):
        c = Config(os.path.join(os.sep, "proj", "theme.config.json"), {})
        self.assertEqual(self.norm(c.home), self.norm(os.path.join(os.sep, "proj", "theme-builder")))

    def test_home_is_independent_of_root_option(self):
        c = Config(os.path.join(os.sep, "proj", "themeforge", "theme.config.json"), {"root": "../app"})
        self.assertEqual(self.norm(c.home), self.norm(os.path.join(os.sep, "proj", "themeforge")))

    def test_default_tokens_dir_is_under_home(self):
        c = Config(os.path.join(os.sep, "proj", "themeforge", "theme.config.json"), {})
        self.assertEqual(self.norm(c.tokens_dir), self.norm(os.path.join(os.sep, "proj", "themeforge", "tokens")))
        c = Config(os.path.join(os.sep, "proj", "theme.config.json"), {})
        self.assertEqual(self.norm(c.tokens_dir), self.norm(os.path.join(os.sep, "proj", "theme-builder", "tokens")))

    def test_explicit_tokens_dir_is_relative_to_root(self):
        c = Config(os.path.join(os.sep, "proj", "themeforge", "theme.config.json"), {"tokens_dir": "design/tokens"})
        self.assertEqual(self.norm(c.tokens_dir), self.norm(os.path.join(os.sep, "proj", "design", "tokens")))

    def test_layer_file_uses_home_tokens(self):
        c = Config(os.path.join(os.sep, "proj", "themeforge", "theme.config.json"), {})
        self.assertEqual(self.norm(c.layer_file("foo")),
                         self.norm(os.path.join(os.sep, "proj", "themeforge", "tokens", "foo.tokens.json")))


class ThemeLayersTests(unittest.TestCase):
    def cfg(self, **data):
        return Config(os.path.join(os.sep, "p", "theme.config.json"), data)

    def test_empty_layers_means_base_only(self):
        c = self.cfg(base_layers=["b1", "b2"], themes={"t": ["x"]})
        self.assertEqual(c.theme_layers("t", []), ["b1", "b2"])

    def test_none_layers_uses_theme(self):
        c = self.cfg(base_layers=["b"], themes={"t": ["x", "y"]})
        self.assertEqual(c.theme_layers("t", None), ["b", "x", "y"])

    def test_explicit_layers_override_theme(self):
        c = self.cfg(base_layers=["b"], themes={"t": ["x"]})
        self.assertEqual(c.theme_layers("t", ["z"]), ["b", "z"])

    def test_default_theme_is_explicit_or_first(self):
        self.assertEqual(self.cfg(themes={"a": [], "b": []}).default_theme, "a")
        self.assertEqual(self.cfg(themes={"a": [], "b": []}, default_theme="b").default_theme, "b")

    def test_no_themes_raises(self):
        with self.assertRaisesRegex(ConfigError, "no themes"):
            self.cfg().default_theme

    def test_unknown_theme_lists_known(self):
        with self.assertRaisesRegex(ConfigError, "known: a"):
            self.cfg(themes={"a": []}).theme_layers("zz")

    def test_layer_file_naming(self):
        c = self.cfg()
        self.assertTrue(c.layer_file("foo").endswith(os.path.join("p", "theme-builder", "tokens", "foo.tokens.json")))
        self.assertTrue(c.layer_file("x/y.json").endswith(os.path.join("x", "y.json")))

    def test_section_missing_raises(self):
        with self.assertRaisesRegex(ConfigError, "missing section 'css'"):
            self.cfg().section("css")


if __name__ == "__main__":
    unittest.main()
