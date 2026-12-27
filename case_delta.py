"""Compare two JUnit XML reports and flag newly failing test cases."""

import argparse
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path


def tag(element):
    return element.tag.rsplit("}", 1)[-1]


def read_report(path):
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


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("current", type=Path)
    parser.add_argument("--json", action="store_true", help="emit a JSON array")
    args = parser.parse_args(argv)
    try:
        changes = compare(read_report(args.baseline), read_report(args.current))
    except (ET.ParseError, OSError, ValueError, LookupError) as error:
        print(f"case-delta: {error}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(changes, indent=2))
    elif not changes:
        print("No status changes.")
    else:
        for row in changes:
            label = "::".join(filter(None, (row["suite"], row["classname"], row["name"])))
            print(f"{row['before']} -> {row['after']}  {label}")
    return int(any(row["after"] == "failed" for row in changes))


if __name__ == "__main__":
    sys.exit(main())
