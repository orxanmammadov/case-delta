import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory

from case_delta import main


class ReportTests(unittest.TestCase):
    def run_reports(self, old, new, expected):
        with TemporaryDirectory() as folder:
            base = Path(folder) / "base.xml"
            current = Path(folder) / "current.xml"
            base.write_text(old, encoding="utf-8")
            current.write_text(new, encoding="utf-8")
            with redirect_stdout(io.StringIO()) as output, redirect_stderr(io.StringIO()) as errors:
                self.assertEqual(main([base.as_posix(), current.as_posix(), "--json"]), expected)
            if expected == 2:
                self.assertIn("case-delta", errors.getvalue())
                self.assertEqual(output.getvalue(), "")
                return
            return json.loads(output.getvalue())

    def test_example(self):
        examples = Path(__file__).parent / "examples"
        rows = self.run_reports((examples / "base.xml").read_text(),
                                (examples / "current.xml").read_text(), 1)
        self.assertEqual([(r["name"], r["after"]) for r in rows],
                         [("apply_coupon", "failed"), ("refund", "passed")])

    def test_missing_and_skipped_cases_are_distinct(self):
        old = '<testsuite><testcase name="a"><error/></testcase><testcase name="b"/></testsuite>'
        new = '<testsuite><testcase name="a"><skipped/></testcase></testsuite>'
        rows = self.run_reports(old, new, 0)
        self.assertEqual([r["after"] for r in rows], ["skipped", "absent"])

    def test_new_error_in_nested_namespaced_suite(self):
        base = '<testsuites xmlns="urn:junit"><testsuite name="api"><testcase name="a"/></testsuite></testsuites>'
        current = base.replace("</testsuite>", '<testcase name="b"><error/></testcase></testsuite>')
        self.assertEqual(self.run_reports(base, current, 1)[0]["before"], "absent")

    def test_invalid_inputs(self):
        valid = '<testsuite><testcase name="a"/></testsuite>'
        for bad in ["<", "<testsuite/>", "<other/>", "<testsuite><testcase/></testsuite>",
                    '<testsuite><testcase name="a"/><testcase name="a"/></testsuite>']:
            with self.subTest(bad=bad):
                self.run_reports(valid, bad, 2)


if __name__ == "__main__":
    unittest.main()
