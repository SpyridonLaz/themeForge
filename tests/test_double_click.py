"""Packaged-exe start without arguments (S-5) and the release workflow's exit-code checks (R-8)."""
import contextlib
import io
import os
import re
import sys
import unittest
from unittest import mock

import _util  # noqa: F401  (puts python/ on sys.path)
from themeforge import cli


def run_main(argv, frozen, owns, input_side_effect=None):
    out, err = io.StringIO(), io.StringIO()
    patches = [
        mock.patch.object(cli, "_owns_console", return_value=owns),
        mock.patch("builtins.input", side_effect=input_side_effect, return_value="" ) ,
    ]
    if frozen:
        patches.append(mock.patch.object(sys, "frozen", True, create=True))
    code = None
    with contextlib.ExitStack() as st:
        mocks = [st.enter_context(p) for p in patches]
        st.enter_context(contextlib.redirect_stdout(out))
        st.enter_context(contextlib.redirect_stderr(err))
        try:
            cli.main(argv)
        except SystemExit as e:
            code = e.code
    return code, out.getvalue(), err.getvalue(), mocks[1]


class FrozenNoArgsTests(unittest.TestCase):
    def test_frozen_without_args_prints_help_and_guidance_and_does_not_exit_2(self):
        code, out, _, _ = run_main([], frozen=True, owns=False)
        self.assertIsNone(code)  # returned normally, no SystemExit(2)
        self.assertIn("usage:", out)
        self.assertIn("command-line tool", out)
        self.assertIn("PATH", out)

    def test_pauses_only_when_it_owns_the_console(self):
        _, _, _, inp = run_main([], frozen=True, owns=True)
        inp.assert_called_once()
        self.assertIn("Press Enter", inp.call_args[0][0])

    def test_does_not_wait_when_started_from_a_terminal(self):
        _, _, _, inp = run_main([], frozen=True, owns=False)
        inp.assert_not_called()

    def test_eof_on_input_is_tolerated(self):
        code, out, err, inp = run_main([], frozen=True, owns=True, input_side_effect=EOFError)
        inp.assert_called_once()
        self.assertIsNone(code)
        self.assertNotIn("Traceback", err)

    def test_frozen_with_args_is_a_normal_run(self):
        code, _, _, inp = run_main(["--version"], frozen=True, owns=True)
        inp.assert_not_called()
        self.assertEqual(code, 0)


class NotFrozenNoArgsTests(unittest.TestCase):
    def test_not_frozen_without_args_prints_help_and_exits_2(self):
        self.assertFalse(getattr(sys, "frozen", False))
        code, out, _, inp = run_main([], frozen=False, owns=True)
        self.assertEqual(code, 2)
        self.assertIn("usage:", out)
        inp.assert_not_called()


class OwnsConsoleTests(unittest.TestCase):
    def test_false_off_windows(self):
        with mock.patch.object(cli.os, "name", "posix"):
            self.assertFalse(cli._owns_console())

    @unittest.skipUnless(os.name == "nt", "ctypes.windll is Windows only")
    def test_true_only_when_one_process_on_the_console(self):
        for count, expected in ((1, True), (2, False), (0, False), (5, False)):
            with self.subTest(count=count):
                with mock.patch("ctypes.windll.kernel32.GetConsoleProcessList", return_value=count):
                    self.assertIs(cli._owns_console(), expected)

    @unittest.skipUnless(os.name == "nt", "ctypes.windll is Windows only")
    def test_false_on_any_error(self):
        with mock.patch("ctypes.windll.kernel32.GetConsoleProcessList", side_effect=OSError("no console")):
            self.assertFalse(cli._owns_console())

    def test_false_on_error_even_when_nt(self):
        with mock.patch.object(cli.os, "name", "nt"), mock.patch.dict(sys.modules, {"ctypes": None}):
            self.assertFalse(cli._owns_console())  # import ctypes raises ImportError


WORKFLOW = os.path.join(_util.REPO, ".github", "workflows", "launcher-release.yml")
NATIVE = re.compile(r"^\s*(python|node|npm|pyinstaller|git)\b", re.I)
CHECK = re.compile(r"\$LASTEXITCODE|\$code\b")


def run_blocks(text, step_name):
    """Lines of the `run: |` block of the named step."""
    m = re.search(r"- name: " + re.escape(step_name) + r"\n(.*?)(?=\n      - name: |\Z)", text, re.S)
    assert m, f"step {step_name} not found"
    lines = m.group(1).split("\n")
    i = next(n for n, l in enumerate(lines) if l.strip().startswith("run:"))
    return [l for l in lines[i + 1:] if l.strip()]


def unchecked(lines):
    """Native command lines not followed (same or next line) by an exit-code check."""
    bad = []
    for n, l in enumerate(lines):
        if not NATIVE.match(l):
            continue
        nxt = lines[n + 1] if n + 1 < len(lines) else ""
        if not ((CHECK.search(l) and "exit" in l) or (CHECK.search(nxt) and "exit" in nxt)):
            bad.append(l.strip())
    return bad


class WorkflowExitCodeTests(unittest.TestCase):
    def test_every_native_command_in_test_and_build_is_followed_by_an_exit_code_check(self):
        if not os.path.isfile(WORKFLOW):
            self.skipTest("no workflow file")
        with open(WORKFLOW, encoding="utf-8") as fh:
            text = fh.read()
        for step in ("Test", "Build"):
            lines = run_blocks(text, step)
            self.assertTrue(any(NATIVE.match(l) for l in lines), f"{step}: no native command found (parser out of date?)")
            self.assertEqual(unchecked(lines), [], step)

    def test_checker_flags_an_unchecked_command(self):
        fake = ("      - name: Test\n        run: |\n          python -m foo\n          python -m bar\n"
                "          if ($LASTEXITCODE) { exit $LASTEXITCODE }\n")
        self.assertEqual(unchecked(run_blocks(fake, "Test")), ["python -m foo"])


if __name__ == "__main__":
    unittest.main()
