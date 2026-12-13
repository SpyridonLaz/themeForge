"""Shared helpers: a throwaway copy of the GitForge fixture, never the fixture itself."""
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
FIXTURE = os.path.join(HERE, "fixtures", "gitforge")
sys.path.insert(0, os.path.join(REPO, "python"))

from themebuilder import config  # noqa: E402


class FixtureCase(unittest.TestCase):
    """Each test gets self.root (a copy of the fixture) and self.cfg."""

    def setUp(self):
        self._tmp = tempfile.mkdtemp(prefix="tb-test-")
        self.addCleanup(shutil.rmtree, self._tmp, True)
        self.root = os.path.join(self._tmp, "proj")
        shutil.copytree(FIXTURE, self.root, ignore=shutil.ignore_patterns("legacy"))
        os.makedirs(os.path.join(self.root, "src", "renderer"), exist_ok=True)
        self.cfg = config.find_config(start=self.root)

    def read(self, rel):
        with open(os.path.join(self.root, rel), "rb") as fh:
            return fh.read()

    def write(self, rel, data):
        p = os.path.join(self.root, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "wb") as fh:
            fh.write(data if isinstance(data, bytes) else data.encode("utf-8"))
        return p
