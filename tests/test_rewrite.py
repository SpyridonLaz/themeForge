import unittest

import _util  # noqa: F401  (sets sys.path)
from themebuilder import rewrite


class SizedTests(unittest.TestCase):
    def run_sized(self, css, rules):
        return rewrite.run(css, [{"sized": rules}])

    def test_replaces_first_px_value_in_exact_selector(self):
        css = ".btn { height: 28px; width: 10px; }\n"
        out = self.run_sized(css, [[".btn", "height", "var(--h)"]])
        self.assertEqual(out, ".btn { height: var(--h); width: 10px; }\n")

    def test_only_first_occurrence_in_rule(self):
        css = ".btn { height: 28px; height: 30px; }\n"
        out = self.run_sized(css, [[".btn", "height", "var(--h)"]])
        self.assertEqual(out, ".btn { height: var(--h); height: 30px; }\n")

    def test_does_not_touch_longer_selector(self):
        css = ".btn.xs { height: 22px; }\n.btn { height: 28px; }\n"
        out = self.run_sized(css, [[".btn", "height", "var(--h)"]])
        self.assertEqual(out, ".btn.xs { height: 22px; }\n.btn { height: var(--h); }\n")

    def test_does_not_touch_selector_that_merely_contains_it(self):
        css = ".x .btn { height: 28px; }\n"
        self.assertEqual(self.run_sized(css, [[".btn", "height", "v"]]), css)

    def test_property_name_is_not_matched_as_suffix(self):
        css = ".btn { min-height: 28px; height: 20px; }\n"
        out = self.run_sized(css, [[".btn", "height", "var(--h)"]])
        self.assertEqual(out, ".btn { min-height: 28px; height: var(--h); }\n")

    def test_non_px_value_untouched(self):
        css = ".btn { height: 2em; }\n"
        self.assertEqual(self.run_sized(css, [[".btn", "height", "v"]]), css)


class OtherStepTests(unittest.TestCase):
    def test_replace_all_occurrences(self):
        self.assertEqual(rewrite.run("a b a", [{"replace": [["a", "X"]]}]), "X b X")

    def test_regex_with_backreference(self):
        self.assertEqual(rewrite.run("w: 5px", [{"regex": [[r"(\w): (\d+)px", r"\1=\2"]]}]), "w=5")

    def test_map_replaces_mapped_values_only(self):
        step = {"map": {"pattern": r"\b(height):\s*(\d+px)", "key": 2,
                        "values": {"28px": "control-height-md"}, "template": r"\1: var(--{value})"}}
        out = rewrite.run("a{height: 28px} b{height: 99px}", [step])
        self.assertEqual(out, "a{height: var(--control-height-md)} b{height: 99px}")

    def test_map_default_template_and_key(self):
        step = {"map": {"pattern": r"c-(\w+)", "values": {"red": "color-red"}}}
        self.assertEqual(rewrite.run("c-red c-blue", [step]), "var(--color-red) c-blue")

    def test_map_applies_to_every_match(self):
        step = {"map": {"pattern": r"c-(\w+)", "values": {"red": "r"}}}
        self.assertEqual(rewrite.run("c-red c-red", [step]), "var(--r) var(--r)")

    def test_map_within_rewrites_inside_group_only(self):
        step = {"map_within": {"pattern": r"\b(padding|gap):\s*([^;}]+)", "group": 2, "inner": r"\b(\d+px)\b",
                               "values": {"4px": "space-xs", "8px": "space-md"}, "template": "var(--{value})"}}
        out = rewrite.run("a{padding: 4px 8px 3px; margin: 4px}", [step])
        self.assertEqual(out, "a{padding: var(--space-xs) var(--space-md) 3px; margin: 4px}")

    def test_map_within_default_group_is_two(self):
        step = {"map_within": {"pattern": r"(gap):\s*([^;}]+)", "inner": r"(\d+px)", "values": {"4px": "s"},
                               "template": "var(--{value})"}}
        self.assertEqual(rewrite.run("gap: 4px", [step]), "gap: var(--s)")

    def test_steps_run_in_order(self):
        out = rewrite.run("a", [{"replace": [["a", "b"]]}, {"replace": [["b", "c"]]}])
        self.assertEqual(out, "c")

    def test_none_or_empty_pipeline_is_identity(self):
        self.assertEqual(rewrite.run("x", None), "x")
        self.assertEqual(rewrite.run("x", []), "x")

    def test_unknown_step_raises(self):
        with self.assertRaisesRegex(ValueError, "unknown rewrite step"):
            rewrite.run("x", [{"frobnicate": []}])

    def test_step_with_two_keys_raises(self):
        with self.assertRaisesRegex(ValueError, "exactly one key"):
            rewrite.run("x", [{"replace": [], "regex": []}])


if __name__ == "__main__":
    unittest.main()
