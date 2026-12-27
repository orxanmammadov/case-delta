"""Compare two JUnit XML reports and flag newly failing test cases."""

import argparse
import json
import os
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path


def tag(element):
    return element.tag.rsplit("}", 1)[-1]


def reason(case):
    """The first line of the failure message, for people who read the comparison."""
    for child in case:
        if tag(child) in {"failure", "error"}:
            text = (child.get("message") or child.text or "").strip()
            if text:
                line = text.splitlines()[0].strip()
                return line if len(line) <= 200 else line[:199] + "…"
    return None


def read_xml(path, reasons=None):
    root = ET.parse(path).getroot()
    if tag(root) not in {"testsuite", "testsuites"}:
        raise ValueError(f"{path}: expected a JUnit testsuite or testsuites")

    results = {}
    for suite in root.iter():
        if tag(suite) != "testsuite":
            continue
        for case in suite:
            if tag(case) != "testcase":
                continue
            name = case.get("name")
            if not name:
                raise ValueError(f"{path}: unnamed test case")
            key = (suite.get("name", ""), case.get("classname", ""), name)
            if key in results:
                raise ValueError(f"{path}: ambiguous duplicate test {key!r}")
            children = {tag(child) for child in case}
            if children & {"failure", "error"}:
                results[key] = "failed"
                if reasons is not None:
                    reasons[key] = reason(case)
            elif "skipped" in children:
                results[key] = "skipped"
            else:
                results[key] = "passed"
    if not results:
        raise ValueError(f"{path}: no test cases found")
    return results


def read_report(path, reasons=None):
    """Statuses by test. "reasons" collects the messages of failed tests."""
    path = Path(path)
    if not path.is_dir():
        return read_xml(path, reasons)

    results = {}
    sources = {}
    # Never silently compare a partial directory if a subfolder is unreadable.
    def raise_error(error):
        raise error

    for folder, dirs, files in os.walk(path, onerror=raise_error):
        dirs.sort()
        for filename in sorted(files):
            if not filename.lower().endswith(".xml"):
                continue
            report = Path(folder) / filename
            for key, status in read_xml(report, reasons).items():
                if key in results:
                    raise ValueError(f"duplicate test {key!r} in {sources[key]} and {report}")
                results[key] = status
                sources[key] = report
    if not results:
        raise ValueError(f"{path}: no XML reports found")
    return results


def compare(before, after, reasons=None):
    changes = []
    for key in sorted(before.keys() | after.keys()):
        old = before.get(key, "absent")
        new = after.get(key, "absent")
        if old == new:
            continue
        suite, classname, name = key
        changes.append(dict(suite=suite, classname=classname, name=name,
                            before=old, after=new, message=(reasons or {}).get(key)))
    return changes


def case_label(row):
    return "::".join(filter(None, (row["suite"], row["classname"], row["name"])))


def code(text):
    """Keep Markdown in names and messages literal."""
    longest = max(map(len, re.findall(r"`+", text)), default=0)
    fence = "`" * (longest + 1)
    return f"{fence} {text} {fence}"


def print_markdown(changes):
    failures = sum(row["after"] == "failed" for row in changes)
    print("### Test changes\n")
    print(f"New failures: **{failures}** / Total changes: **{len(changes)}**")
    if changes:
        print("\n| Test | Before | After |")
        print("| --- | --- | --- |")
        for row in changes:
            label = " ".join(case_label(row).splitlines())
            safe = code(label).replace("|", r"\|")
            print(f"| {safe} | {row['before']} | {row['after']} |")
    failed = [row for row in changes if row["after"] == "failed" and row.get("message")]
    if failed:
        print("\n**Why they fail**\n")
        for row in failed:
            print(f"- {code(' '.join(case_label(row).splitlines()))}: {code(row['message'])}")


def comparison_status(changes, fail_on_missing, fail_on_skipped):
    blocking = {"failed"}
    if fail_on_missing:
        blocking.add("absent")
    if fail_on_skipped:
        blocking.add("skipped")
    return int(any(row["after"] in blocking for row in changes))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path, help="previous XML report or directory")
    parser.add_argument("current", type=Path, help="current XML report or directory")
    output = parser.add_mutually_exclusive_group()
    output.add_argument("--json", action="store_true", help="emit a JSON array")
    output.add_argument("--markdown", action="store_true", help="write a Markdown summary")
    parser.add_argument("--fail-on-missing", action="store_true",
                        help="also fail if a baseline test disappears")
    parser.add_argument("--fail-on-skipped", action="store_true",
                        help="also fail on newly skipped tests")
    args = parser.parse_args(argv)
    try:
        reasons = {}
        changes = compare(read_report(args.baseline), read_report(args.current, reasons), reasons)
    except (ET.ParseError, OSError, ValueError, LookupError) as error:
        print(f"case-delta: {error}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(changes, indent=2))
    elif args.markdown:
        print_markdown(changes)
    elif not changes:
        print("No status changes.")
    else:
        for row in changes:
            print(f"{row['before']} -> {row['after']}  {case_label(row)}")
            if row["message"]:
                print(f"                  {row['message']}")

    return comparison_status(changes, args.fail_on_missing, args.fail_on_skipped)


if __name__ == "__main__":
    sys.exit(main())
