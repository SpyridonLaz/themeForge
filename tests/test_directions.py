import json
import os
import unittest

import _util
from _util import FixtureCase
from themebuilder import directions

TOKENS = os.path.join(_util.FIXTURE, "theme-builder", "tokens")


def load(p):
    with open(p, encoding="utf-8") as fh:
        return json.load(fh)


class DirectionsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.spec = load(os.path.join(TOKENS, "directions.json"))
        cls.built = directions.build(cls.spec)

    def test_every_direction_matches_fixture_tree(self):
        names = [f for f in os.listdir(TOKENS) if f.startswith("direction-")]
        self.assertTrue(names)
        for f in names:
            with self.subTest(f=f):
                self.assertEqual(self.built[f], load(os.path.join(TOKENS, f)))

    def test_structure_matches_fixture_tree(self):
        self.assertEqual(self.built["structure.tokens.json"], load(os.path.join(TOKENS, "structure.tokens.json")))

    def test_one_file_per_direction_plus_structure(self):
        self.assertEqual(set(self.built), {f"direction-{n}.tokens.json" for n in self.spec["directions"]} | {"structure.tokens.json"})

    def test_spec_without_directions_only_writes_structure(self):
        self.assertEqual(list(directions.build({})), ["structure.tokens.json"])

    def test_spec_structure_override_replaces_default(self):
        out = directions.build({"structure": {"radius.control": ["dimension", "9px"]}})["structure.tokens.json"]
        self.assertEqual(out["radius"]["control"]["$value"], "9px")

    def test_same_hex_light_and_dark_has_no_dark_extension(self):
        spec = {"directions": {"x": {"colors": {"color.bg.canvas": ["#ABCDEF", "#abcdef"]}}}}
        tok = directions.build(spec)["direction-x.tokens.json"]["color"]["bg"]["canvas"]
        self.assertNotIn("$extensions", tok)
        self.assertRegex(tok["$value"], r"^\{color\.x\.[a-z0-9.-]+\}$")

    def test_structure_mode_override_written_as_extension(self):
        spec = {"directions": {"x": {"structure": {"size.row": {"value": "22px", "modes": {"compact": "20px"}}}}}}
        tok = directions.build(spec)["direction-x.tokens.json"]["size"]["row"]
        self.assertEqual(tok["$value"], "22px")
        self.assertEqual(tok["$extensions"]["theme-builder"]["modes"], {"compact": "20px"})

    def test_why_becomes_description_and_defaults_to_name(self):
        out = directions.build({"directions": {"x": {"why": "because"}, "y": {}}})
        self.assertEqual(out["direction-x.tokens.json"]["$description"], "because")
        self.assertEqual(out["direction-y.tokens.json"]["$description"], "y")


class DirectionsWriteTests(FixtureCase):
    def test_write_creates_files_that_equal_fixture(self):
        out = os.path.join(self.root, "gen")
        written = directions.write(load(os.path.join(TOKENS, "directions.json")), out)
        self.assertIn("structure.tokens.json", written)
        for f in written:
            with self.subTest(f=f):
                self.assertEqual(load(os.path.join(out, f)), load(os.path.join(TOKENS, f)))


if __name__ == "__main__":
    unittest.main()
