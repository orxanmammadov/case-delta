# case-delta

[![CI](https://github.com/orxanmammadov/case-delta/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/orxanmammadov/case-delta/actions/workflows/tests.yml) [![License](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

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

### Where the baseline comes from

This complete workflow keeps the report of the main branch in the Actions cache and compares every pull request with it. Replace the `pytest` line with your own test command.

```yaml
name: Tests
on:
  push:
    branches: [main]
  pull_request:
permissions:
  contents: read
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
      - run: pip install pytest
      # Known failures must not stop the job before the comparison.
      - run: pytest --junitxml=current.xml || test -s current.xml

      - name: Restore the report of the main branch
        if: github.event_name == 'pull_request'
        uses: actions/cache/restore@v6
        with:
          path: baseline.xml
          key: junit-${{ github.sha }}
          restore-keys: junit-
      - name: Check for new failures
        if: github.event_name == 'pull_request' && hashFiles('baseline.xml') != ''
        uses: orxanmammadov/case-delta@v1
        with:
          baseline: baseline.xml
          current: current.xml

      - if: github.event_name == 'push'
        run: cp current.xml baseline.xml
      - name: Save the report of the main branch
        if: github.event_name == 'push'
        uses: actions/cache/save@v6
        with:
          path: baseline.xml
          key: junit-${{ github.sha }}
```

The first pull request needs one run on `main` before it. Until then the comparison is skipped. The job turns red only for new failures, so read the test step for the ones you already have.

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

Run it without installing anything, with [uv](https://docs.astral.sh/uv/):

```sh
uvx --from git+https://github.com/orxanmammadov/case-delta case-delta baseline.xml current.xml
```

Or install it with `pipx install git+https://github.com/orxanmammadov/case-delta`. It needs Python 3.10+ and nothing else.

From a checkout of this repository, run the example:

```sh
python case_delta.py examples/base.xml examples/current.xml
```

```text
passed -> failed  checkout::apply_coupon
                  expected total 90, got 100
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

Cases match by immediate suite name, class name and test name. Keep those stable between runs. Duplicate identities are rejected, so consolidate retries first. Both errors and failures count as failed. Skipped and absent cases are reported separately. Durations are ignored. The first line of a failure message is shown but never compared.

Run the tests with `python -m unittest -v`.

## License

[MIT](LICENSE)
