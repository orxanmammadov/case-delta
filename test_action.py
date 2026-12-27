import tempfile
import unittest
from pathlib import Path

from action import run


class ActionTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name)
        self.output = root / "outputs"
        self.summary = root / "summary"
        self.baseline = root / "previous run.xml"
        self.current = root / "current run.xml"
        self.env = {
            "CASE_BASELINE": str(self.baseline),
            "CASE_CURRENT": str(self.current),
            "CASE_FAIL_MISSING": "false",
            "CASE_FAIL_SKIPPED": "false",
            "GITHUB_OUTPUT": str(self.output),
            "GITHUB_STEP_SUMMARY": str(self.summary),
        }
        self.baseline.write_text('<testsuite><testcase name="a"/></testsuite>')

    def test_regression_writes_summary_and_counts_before_failing(self):
        self.current.write_text('<testsuite><testcase name="a"><failure/></testcase></testsuite>')
        self.assertEqual(run(self.env), 1)
        self.assertIn("passed | failed", self.summary.read_text())
        self.assertEqual(self.output.read_text(), "new-failures=1\nchanges=1\n")

    def test_strict_flags(self):
        self.current.write_text('<testsuite><testcase name="b"><skipped/></testcase></testsuite>')
        self.assertEqual(run(self.env), 0)
        for option in ["CASE_FAIL_MISSING", "CASE_FAIL_SKIPPED"]:
            with self.subTest(option=option):
                self.assertEqual(run({**self.env, option: "true"}), 1)

    def test_invalid_inputs_do_not_emit_counts(self):
        for key, value in [("CASE_BASELINE", ""), ("CASE_FAIL_MISSING", "yes"),
                           ("CASE_CURRENT", str(self.current))]:
            with self.subTest(key=key):
                self.assertEqual(run({**self.env, key: value}), 2)
                self.assertFalse(self.output.exists())
                self.assertFalse(self.summary.exists())
