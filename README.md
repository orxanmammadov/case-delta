# case-delta

[![CI](https://github.com/orxanmammadov/case-delta/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/orxanmammadov/case-delta/actions/workflows/tests.yml)

Compare JUnit XML reports in CI. Fail the job when a test starts failing, even if a different test recovered and the total failure count stayed the same.

## GitHub Action

Add this step after your job has produced or downloaded both reports. The action runs on Ubuntu with Bash and Python 3.10+ and uses only the standard library. Paths are relative to the job workspace.

```yaml
- name: Check for new failures
  uses: orxanmammadov/case-delta@v1
  with:
    baseline: reports/baseline.xml
    current: reports/current.xml
```

The action adds a Markdown table to the job summary when tests change. A newly failing test fails the step. An unreadable or ambiguous report also fails the step. If the test runner itself exits early, make sure your workflow still reaches the comparison step.

### Compare multiple reports and read the counts

This example uses reports already present in the workspace. It also treats missing tests and newly skipped tests as regressions. Both options default to `false`.

```yaml
- name: Compare test shards
  id: delta
  uses: orxanmammadov/case-delta@v1
  with:
    baseline: reports/base/
    current: reports/current/
    fail-on-missing: 'true'
    fail-on-skipped: 'true'

- name: Print comparison counts
  if: always() && steps.delta.outputs.changes != ''
  env:
    FAILURES: ${{ steps.delta.outputs.new-failures }}
    CHANGES: ${{ steps.delta.outputs.changes }}
  run: echo "$FAILURES new failures across $CHANGES changed tests"
```

`new-failures` counts tests that entered the failed state. `changes` includes recoveries, additions, removals and skips. A strict check can fail with zero new failures. Invalid input produces no counts.

## Try the CLI

From a checkout of this repository, run the example with Python 3.10+.

```sh
python case_delta.py examples/base.xml examples/current.xml
```

```text
passed -> failed  checkout::apply_coupon
failed -> passed  checkout::refund
```

Both runs have two failures. The existing failure in `tax` is omitted. The new failure in `apply_coupon` makes this command exit with code 1.

## Compare parallel test runs

Pass a file or a directory on either side. For example, compare one baseline with reports from multiple test jobs.

```sh
python case_delta.py baseline.xml artifacts/current/ --fail-on-missing
```

Each directory is searched recursively for `.xml` files. Use a directory containing only JUnit reports. Files can move between jobs because the file path is not part of a test's identity. If two files contain the same test, the error lists both paths.

| Option | Additional reason to exit with code 1 |
| --- | --- |
| `--fail-on-missing` | A baseline test is absent from the current reports |
| `--fail-on-skipped` | A test becomes skipped or first appears as skipped |

Combine both flags to catch missing shards and newly disabled tests. Tests skipped in both runs stay silent.

## CLI output and exit codes

```sh
python case_delta.py reports/base/ reports/current/ --markdown > summary.md
python case_delta.py baseline.xml current.xml --json > changes.json
```

| Exit | Meaning |
| --- | --- |
| 0 | No new failures or changes blocked by the selected flags |
| 1 | A new failure or a change blocked by the selected flags |
| 2 | Invalid arguments, unreadable, empty or ambiguous report |

Cases match by immediate suite name, class name and test name. Keep those stable between runs. Duplicate identities are rejected, so consolidate retries first. Both errors and failures count as failed. Skipped and absent cases are reported separately. Durations and failure messages are ignored.

Run the tests with `python -m unittest -v`.
