import json
import os
import subprocess
import sys
import unittest

import _util
from _util import FixtureCase

ENV = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONPATH": os.path.join(_util.REPO, "python")}


class CliCase(FixtureCase):
    def tb(self, *args, cwd=None):
        return subprocess.run([sys.executable, "-m", "themeforge", *args], cwd=cwd or self.root,
                              env=ENV, capture_output=True, text=True, encoding="utf-8")


class VerifyApplyTests(CliCase):
    def test_verify_exit_1_when_output_missing_or_stale(self):
        self.write("src/renderer/styles.css", "stale\n")
        r = self.tb("verify")
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertIn("themeforge apply", r.stderr)

    def test_apply_then_verify_exit_0(self):
        r = self.tb("apply")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("wrote", r.stdout)
        self.assertEqual(self.tb("verify").returncode, 0)

    def test_apply_matches_golden(self):
        self.tb("apply")
        with open(os.path.join(_util.FIXTURE, "expected", "styles.css"), "rb") as fh:
            self.assertEqual(self.read("src/renderer/styles.css"), fh.read())

    def test_apply_twice_identical(self):
        self.tb("apply")
        a = self.read("src/renderer/styles.css")
        self.tb("apply")
        self.assertEqual(a, self.read("src/renderer/styles.css"))

    def test_verify_works_from_subfolder(self):
        self.tb("apply")
        self.assertEqual(self.tb("verify", cwd=os.path.join(self.root, "theme-builder", "tokens")).returncode, 0)

    def test_verify_with_explicit_config(self):
        self.tb("apply")
        cfgp = os.path.join(self.root, "theme-builder", "theme.config.json")
        self.assertEqual(self.tb("verify", "--config", cfgp, cwd=self._tmp).returncode, 0)

    def test_verify_after_theme_edit_detects_difference(self):
        self.tb("apply")
        self.assertEqual(self.tb("verify", "--theme", "deep-teal").returncode, 1)

    def test_apply_with_theme_flag(self):
        self.assertEqual(self.tb("apply", "--theme", "deep-teal").returncode, 0)
        self.assertEqual(self.tb("verify", "--theme", "deep-teal").returncode, 0)

    def test_unknown_theme_exit_1_without_traceback(self):
        r = self.tb("apply", "--theme", "nope")
        self.assertEqual(r.returncode, 1)
        self.assertNotIn("Traceback", r.stderr)
        self.assertIn("unknown theme", r.stderr)

    def test_no_config_exit_1(self):
        empty = os.path.join(self._tmp, "empty")
        os.makedirs(empty)
        r = self.tb("verify", cwd=empty)
        if r.returncode != 1 and "no theme-builder/theme.config.json" not in r.stderr:
            self.skipTest("a config exists above the temp dir")
        self.assertEqual(r.returncode, 1)
        self.assertNotIn("Traceback", r.stderr)

    def test_no_command_exit_2(self):
        self.assertEqual(self.tb().returncode, 2)

    def test_version(self):
        r = self.tb("--version")
        self.assertEqual(r.returncode, 0)
        self.assertRegex(r.stdout, r"^themeforge \d")


class AliasAndRenamedHomeTests(CliCase):
    def run_script(self, name, *args):
        import shutil
        exe = shutil.which(name)
        if not exe:
            self.skipTest(f"{name} is not on PATH")
        return subprocess.run([exe, *args], cwd=self.root, env=ENV, capture_output=True, text=True, encoding="utf-8")

    def test_themeforge_script_prints_version(self):
        r = self.run_script("themeforge", "--version")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertRegex(r.stdout, r"^themeforge \d")

    def test_tb_alias_still_works(self):
        r = self.run_script("tb", "--version")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertRegex(r.stdout, r"^themeforge \d")

    def test_tb_alias_verifies_like_themeforge(self):
        self.assertEqual(self.run_script("themeforge", "apply").returncode, 0)
        self.assertEqual(self.run_script("tb", "verify").returncode, 0)

    def test_messages_name_themeforge_not_tb(self):
        self.write("src/renderer/styles.css", "stale\n")
        r = self.tb("verify")
        self.assertNotIn("run tb ", r.stderr)

    def test_not_found_message_names_both_folders(self):
        empty = os.path.join(self._tmp, "empty2")
        os.makedirs(empty)
        r = self.tb("verify", cwd=empty)
        if r.returncode == 0:
            self.skipTest("a config exists above the temp dir")
        self.assertIn("theme-builder/theme.config.json", r.stderr)
        self.assertIn("themeforge/theme.config.json", r.stderr)

    def _move_home(self):
        import shutil
        old = os.path.join(self.root, "theme-builder")
        new = os.path.join(self.root, "themeforge")
        shutil.move(old, new)
        cfgp = os.path.join(new, "theme.config.json")
        with open(cfgp, encoding="utf-8") as fh:
            text = fh.read().replace("theme-builder/", "themeforge/")
        with open(cfgp, "w", encoding="utf-8") as fh:
            fh.write(text)
        return new

    def test_themeforge_folder_project_applies_and_verifies(self):
        self._move_home()
        r = self.tb("apply")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.tb("verify").returncode, 0)
        with open(os.path.join(_util.FIXTURE, "expected", "styles.css"), "rb") as fh:
            expected = fh.read().split(b"\n", 1)[1]  # first line is the header text, which the move rewrote
        self.assertEqual(self.read("src/renderer/styles.css").split(b"\n", 1)[1], expected)

    def test_default_output_folders_follow_the_config_home(self):
        home = self._move_home()
        self.assertEqual(self.tb("export", "css", "--theme", "crisp").returncode, 0)
        self.assertTrue(os.path.isfile(os.path.join(home, "export", "crisp.tokens.css")))
        self.assertFalse(os.path.exists(os.path.join(self.root, "theme-builder")))
        r = self.tb("mocks")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(os.path.isfile(os.path.join(home, "editor.html")))
        self.assertTrue(os.path.isfile(os.path.join(home, "mocks", "crisp.html")))
        self.assertFalse(os.path.exists(os.path.join(self.root, "theme-builder")))

    def test_import_in_themeforge_project_writes_into_its_tokens_folder(self):
        home = self._move_home()
        src = self.write("exp.tokens.css", ":root { --color-text-primary: #111111; }\n")
        r = self.tb("import", src, "mine", "--theme", "crisp")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(os.path.isfile(os.path.join(home, "tokens", "mine.tokens.json")))


class ExportCliTests(CliCase):
    def test_unknown_export_format_exit_2(self):
        r = self.tb("export", "bogus")
        self.assertEqual(r.returncode, 2)
        self.assertIn("unknown format", r.stderr)

    def test_export_css_writes_to_default_dir(self):
        r = self.tb("export", "css", "--theme", "crisp")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(os.path.isfile(os.path.join(self.root, "theme-builder", "export", "crisp.tokens.css")))

    def test_export_runtime_writes_to_configured_out_dir(self):
        r = self.tb("export", "runtime")
        self.assertEqual(r.returncode, 0, r.stderr)
        d = os.path.join(self.root, "src", "renderer", "themes")
        self.assertTrue(os.path.isfile(os.path.join(d, "themes.css")))
        json.loads(self.read("src/renderer/themes/themes.json"))

    def test_export_json_with_out(self):
        r = self.tb("export", "json", "--out", "outx", "--theme", "slate")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(os.path.isfile(os.path.join(self.root, "outx", "slate.tokens.flat.json")))


class ImportCliTests(CliCase):
    def src(self, text='[data-theme="light"] {}\n:root { --color-text-primary: #111111; }\n'):
        return self.write("exp.tokens.css", text)

    def test_import_writes_layer_exit_0(self):
        r = self.tb("import", self.src(), "mine", "--theme", "crisp")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("1 tokens changed", r.stdout)
        self.assertTrue(os.path.isfile(os.path.join(self.root, "theme-builder", "tokens", "mine.tokens.json")))

    def test_import_bad_names_exit_1_and_write_nothing(self):
        src = self.src()
        before = sorted(os.listdir(os.path.join(self.root, "theme-builder", "tokens")))
        for bad in ["crisp-x/..", "Upper", "baseline", "direction-foo", "a b"]:
            with self.subTest(name=bad):
                r = self.tb("import", src, bad, "--theme", "crisp")
                self.assertEqual(r.returncode, 1)
                self.assertIn("bad layer name", r.stderr)
                self.assertNotIn("Traceback", r.stderr)
        self.assertEqual(sorted(os.listdir(os.path.join(self.root, "theme-builder", "tokens"))), before)

    def test_import_existing_layer_needs_force(self):
        src = self.src()
        self.assertEqual(self.tb("import", src, "mine", "--theme", "crisp").returncode, 0)
        r = self.tb("import", src, "mine", "--theme", "crisp")
        self.assertEqual(r.returncode, 1)
        self.assertIn("--force", r.stderr)
        self.assertNotIn("Traceback", r.stderr)

    def test_import_force_overwrites_existing_layer(self):
        self.assertEqual(self.tb("import", self.src(), "mine", "--theme", "crisp").returncode, 0)
        src2 = self.write("exp2.tokens.css", ":root { --color-text-primary: #222222; }\n")
        r = self.tb("import", src2, "mine", "--theme", "crisp", "--force")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("#222222", self.read("theme-builder/tokens/mine.tokens.json").decode("utf-8"))

    def test_import_name_used_by_another_theme_rejected_even_with_force(self):
        before = self.read("theme-builder/tokens/indigo.tokens.json")
        r = self.tb("import", self.src(), "indigo", "--theme", "crisp", "--force")
        self.assertEqual(r.returncode, 1)
        self.assertIn("used by a theme", r.stderr)
        self.assertEqual(self.read("theme-builder/tokens/indigo.tokens.json"), before)

    def test_import_no_args_is_usage_error(self):
        r = self.tb("import")
        self.assertEqual(r.returncode, 2)
        self.assertIn("usage", r.stderr.lower())

    def test_import_without_root_block_exit_1(self):
        r = self.tb("import", self.src('[data-theme="dark"] { --color-text-primary: #eee; }\n'), "noroot")
        self.assertEqual(r.returncode, 1)
        self.assertIn("no :root block", r.stderr)
        self.assertNotIn("Traceback", r.stderr)

    def test_import_missing_file_exit_1(self):
        r = self.tb("import", os.path.join(self.root, "nope.css"), "x")
        self.assertEqual(r.returncode, 1)
        self.assertNotIn("Traceback", r.stderr)

    def test_import_reports_unknown_vars(self):
        r = self.tb("import", self.src(":root { --not-a-token: 1px; --color-text-primary: #111111; }\n"), "u", "--theme", "crisp")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("ignored (no such token): --not-a-token", r.stdout)


class OtherCommandTests(CliCase):
    def _merged_file(self, fail):
        from themeforge import tokens
        m = tokens.load_merged(self.cfg.theme_files("crisp"))
        if fail:  # text and canvas/surface backgrounds all the same grey: contrast must fail
            def leaves(n, path):
                if "$value" in n:
                    yield path, n
                else:
                    for k, v in n.items():
                        if not k.startswith("$"):
                            yield from leaves(v, path + (k,))
            for path, n in leaves(m["color"], ("color",)):
                if path[1] == "text" or (path[1] == "bg" and path[-1] in ("canvas", "surface")):
                    n["$value"] = "#777777"
                    n.pop("$extensions", None)
        p = os.path.join(self._tmp, "fail.json" if fail else "ok.json")
        with open(p, "w", encoding="utf-8") as fh:
            json.dump(m, fh)
        return p

    def test_passthrough_nonzero_int_exits_1(self):
        r = self.tb("contrast", "--tokens", self._merged_file(True), "--mode", "light")
        self.assertEqual(r.returncode, 1, r.stdout[-300:] + r.stderr)
        self.assertNotIn("Traceback", r.stderr)

    def test_passthrough_zero_exits_0(self):
        r = self.tb("contrast", "#000000", "#ffffff")
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_contrast_passthrough_exit_0(self):
        r = self.tb("contrast", "#000000", "#ffffff")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("21", r.stdout)

    def test_contrast_passthrough_low_contrast_reports(self):
        r = self.tb("contrast", "#777777", "#787878")
        self.assertIn(r.returncode, (0, 1))
        self.assertNotIn("Traceback", r.stderr)

    def test_tokens_passthrough_check(self):
        d = os.path.join(self.root, "theme-builder", "tokens")
        r = self.tb("tokens", "--check", os.path.join(d, "baseline.tokens.json"), os.path.join(d, "structure.tokens.json"))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("0 problems", r.stdout)

    def test_check_no_contrast_exit_0(self):
        r = self.tb("check", "--no-contrast")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        for t in ("crisp-indigo", "slate"):
            self.assertIn(f"== {t}", r.stdout)

    def test_check_single_theme_with_contrast(self):
        r = self.tb("check", "--theme", "crisp")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("contrast light:", r.stdout)
        self.assertIn("contrast dark:", r.stdout)

    def test_directions_regenerates_identical_files(self):
        tdir = os.path.join(self.root, "theme-builder", "tokens")
        def load(f):
            with open(os.path.join(tdir, f), encoding="utf-8") as fh:
                return json.load(fh)
        before = {f: load(f) for f in os.listdir(tdir) if f.endswith(".tokens.json")}
        r = self.tb("directions")
        self.assertEqual(r.returncode, 0, r.stderr)
        for f in os.listdir(tdir):
            if f.startswith("direction-") or f == "structure.tokens.json":
                self.assertEqual(load(f), before[f], f)

    def test_mocks_writes_pages_and_editor(self):
        r = self.tb("mocks")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(os.path.isfile(os.path.join(self.root, "theme-builder", "editor.html")))
        self.assertTrue(os.path.isfile(os.path.join(self.root, "theme-builder", "mocks", "crisp.html")))


class ContrastMainTests(FixtureCase):
    def run_main(self, argv):
        import contextlib
        import io
        from themeforge import contrast
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            r = contrast.main(argv)
        return r, buf.getvalue()

    def test_pair_returns_zero(self):
        r, out = self.run_main(["#000000", "#ffffff"])
        self.assertEqual(r, 0)
        self.assertIn("21.00:1", out)

    def test_tokens_mode_returns_failure_count_matching_report(self):
        import re
        from themeforge import tokens
        p = os.path.join(self._tmp, "merged.json")
        with open(p, "w", encoding="utf-8") as fh:
            json.dump(tokens.load_merged(self.cfg.theme_files("crisp")), fh)
        for mode in ("light", "dark"):
            r, out = self.run_main(["--tokens", p, "--mode", mode])
            self.assertIsInstance(r, int)
            self.assertEqual(r, int(re.search(r"failures=(\d+)", out).group(1)))


if __name__ == "__main__":
    unittest.main()
