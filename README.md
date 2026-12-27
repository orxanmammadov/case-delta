# case-delta

[![CI](https://github.com/orxanmammadov/case-delta/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/orxanmammadov/case-delta/actions/workflows/tests.yml)

Compare JUnit XML reports in CI. Fail the job when a test starts failing, even if a different test recovered and the total failure count stayed the same.

Requires Python 3.10+ and the standard library.

## Try it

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

## Publish a GitHub Actions summary

After checking out the tool and downloading both sets of reports, add this step to your job. Adjust the paths to match your artifacts.

```yaml
- name: Compare test results
  run: |
    python3 case_delta.py reports/base/ reports/current/ \
      --markdown --fail-on-missing >> "$GITHUB_STEP_SUMMARY"
```

The summary shows the number of new failures and a table of changes. The command still returns the CI exit code. For a machine-readable array, use `--json` instead of `--markdown`.

```sh
python case_delta.py baseline.xml current.xml --json > changes.json
```

| Exit | Meaning |
| --- | --- |
| 0 | No new failures or changes blocked by the selected flags |
| 1 | A new failure or a change blocked by the selected flags |
| 2 | Invalid arguments, unreadable, empty or ambiguous report |

Cases match by immediate suite name, class name and test name. Keep those stable between runs. Duplicate identities are rejected, so consolidate retries first. Both errors and failures count as failed. Skipped and absent cases are reported separately. Durations and failure messages are ignored.

Run the tests with `python -m unittest -v`.
