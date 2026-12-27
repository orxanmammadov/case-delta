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


def read_xml(path):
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
            elif "skipped" in children:
                results[key] = "skipped"
            else:
                results[key] = "passed"
    if not results:
        raise ValueError(f"{path}: no test cases found")
    return results


def read_report(path):
    path = Path(path)
    if not path.is_dir():
        return read_xml(path)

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
            for key, status in read_xml(report).items():
                if key in results:
                    raise ValueError(f"duplicate test {key!r} in {sources[key]} and {report}")
                results[key] = status
                sources[key] = report
    if not results:
        raise ValueError(f"{path}: no XML reports found")
    return results


def compare(before, after):
    changes = []
    for key in sorted(before.keys() | after.keys()):
        old = before.get(key, "absent")
        new = after.get(key, "absent")
        if old == new:
            continue
        suite, classname, name = key
        changes.append(dict(suite=suite, classname=classname, name=name,
                            before=old, after=new))
    return changes


def case_label(row):
    return "::".join(filter(None, (row["suite"], row["classname"], row["name"])))


def print_markdown(changes):
    failures = sum(row["after"] == "failed" for row in changes)
    print("### Test changes\n")
    print(f"New failures: **{failures}** / Total changes: **{len(changes)}**")
    if changes:
        print("\n| Test | Before | After |")
        print("| --- | --- | --- |")
        for row in changes:
            label = " ".join(case_label(row).splitlines())
            # Keep Markdown in parameterized test names literal inside the table.
            longest = max(map(len, re.findall(r"`+", label)), default=0)
            fence = "`" * (longest + 1)
            safe = label.replace("|", r"\|")
            print(f"| {fence} {safe} {fence} | {row['before']} | {row['after']} |")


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
        changes = compare(read_report(args.baseline), read_report(args.current))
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

    return comparison_status(changes, args.fail_on_missing, args.fail_on_skipped)


if __name__ == "__main__":
    sys.exit(main())
