"""GitHub Actions entry point for case-delta."""

import os
import sys
from contextlib import redirect_stdout
from xml.etree.ElementTree import ParseError

from case_delta import compare, comparison_status, print_markdown, read_report


def flag(value, name):
    if value.lower() not in ("true", "false"):
        raise ValueError(f"{name} must be true or false")
    return value.lower() == "true"


def run(env):
    try:
        if not env["CASE_BASELINE"].strip() or not env["CASE_CURRENT"].strip():
            raise ValueError("baseline and current are both required")
        missing = flag(env["CASE_FAIL_MISSING"], "fail-on-missing")
        skipped = flag(env["CASE_FAIL_SKIPPED"], "fail-on-skipped")
        reasons = {}
        changes = compare(read_report(env["CASE_BASELINE"]),
                          read_report(env["CASE_CURRENT"], reasons), reasons)
        failures = sum(row["after"] == "failed" for row in changes)
        with open(env["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
            print(f"new-failures={failures}", file=output)
            print(f"changes={len(changes)}", file=output)
        with open(env["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as summary:
            with redirect_stdout(summary):
                print_markdown(changes)
    except (ParseError, OSError, ValueError, LookupError) as error:
        print(f"case-delta: {error}", file=sys.stderr)
        return 2
    print(f"New failures: {failures} / Total changes: {len(changes)}")
    return comparison_status(changes, missing, skipped)


if __name__ == "__main__":
    sys.exit(run(os.environ))
