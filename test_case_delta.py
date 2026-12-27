import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory

from case_delta import main, read_report


class ReportTests(unittest.TestCase):
    def run_reports(self, old, new, expected, *options):
        with TemporaryDirectory() as folder:
            base = Path(folder) / "base.xml"
            current = Path(folder) / "current.xml"
            base.write_text(old, encoding="utf-8")
            current.write_text(new, encoding="utf-8")
            with redirect_stdout(io.StringIO()) as output, redirect_stderr(io.StringIO()) as errors:
                args = [str(base), str(current), *options]
                if "--markdown" not in options:
                    args.append("--json")
                self.assertEqual(main(args), expected)
            if expected == 2:
                self.assertIn("case-delta", errors.getvalue())
                self.assertEqual(output.getvalue(), "")
                return
            if "--markdown" in options:
                return output.getvalue()
            return json.loads(output.getvalue())

    def test_nested_reports(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "shard").mkdir()
            (root / "notes.txt").write_text("ignore")
            with self.assertRaisesRegex(ValueError, "no XML reports"):
                read_report(root)
            xml = '<testsuite><testcase name="a"/></testsuite>'
            (root / "one.xml").write_text(xml)
            other = root / "shard" / "two.XML"
            other.write_text('<testsuite><testcase name="b"><error/></testcase></testsuite>')
            self.assertEqual(read_report(root), {("", "", "a"): "passed", ("", "", "b"): "failed"})
            other.write_text(xml)
            with self.assertRaisesRegex(ValueError, "one.xml.*two.XML"):
                read_report(root)

    def test_missing_policy(self):
        baseline = '<testsuite><testcase name="a"/><testcase name="b"/></testsuite>'
        current = '<testsuite><testcase name="a"/></testsuite>'
        self.run_reports(baseline, current, 1, "--fail-on-missing")
        self.run_reports(baseline, current, 0, "--fail-on-skipped")

    def test_skip_policy_only_blocks_new_skips(self):
        skipped = '<testsuite><testcase name="a"><skipped/></testcase></testsuite>'
        passed = skipped.replace("<skipped/>", "")
        self.run_reports(passed, skipped, 1, "--fail-on-skipped")
        self.run_reports(skipped, skipped, 0, "--fail-on-skipped")
        self.run_reports(passed, skipped, 0, "--fail-on-missing")

    def test_markdown_escapes_names_and_counts_failures(self):
        old = '<testsuite><testcase name="a|b&#10;&lt;tag&gt;`"/></testsuite>'
        new = old.replace('"/>', '"><failure/></testcase>')
        text = self.run_reports(old, new, 1, "--markdown")
        self.assertIn("New failures: **1**", text)
        self.assertIn(r"| `` a\|b <tag>` `` | passed | failed |", text)
        self.assertNotIn("| Test |", self.run_reports(old, old, 0, "--markdown"))

    def test_example(self):
        examples = Path(__file__).parent / "examples"
        rows = self.run_reports((examples / "base.xml").read_text(),
                                (examples / "current.xml").read_text(), 1)
        self.assertEqual([(r["name"], r["after"]) for r in rows],
                         [("apply_coupon", "failed"), ("refund", "passed")])

    def test_failure_messages(self):
        old = '<testsuite><testcase name="a"/><testcase name="b"/><testcase name="c"/></testsuite>'
        new = ('<testsuite><testcase name="a"><failure message="expected `1`&#10;more"/></testcase>'
               '<testcase name="b"><error>\n  Boom\n  at x\n</error></testcase>'
               '<testcase name="c"><failure/></testcase></testsuite>')
        rows = self.run_reports(old, new, 1)
        self.assertEqual([r["message"] for r in rows], ["expected `1`", "Boom", None])
        text = self.run_reports(old, new, 1, "--markdown")
        self.assertIn("- ` a `: `` expected `1` ``", text)
        self.assertNotIn("` c `:", text)
        self.assertEqual([r["message"] for r in self.run_reports(new, old, 0)], [None] * 3)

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
