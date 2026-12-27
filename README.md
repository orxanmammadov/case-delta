# case-delta

Compare two JUnit XML reports in CI. Fail the job when a test starts failing, even if a different test recovered and the total failure count stayed the same.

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

## Use in CI

```sh
python case_delta.py baseline.xml current.xml --json > changes.json
```

| Exit | Meaning |
| --- | --- |
| 0 | No new failures |
| 1 | At least one newly failing case, including a new test that failed |
| 2 | Invalid arguments, unreadable, empty or ambiguous report |

Cases match by immediate suite name, class name and test name. Keep those stable between runs. Duplicate identities are rejected, so consolidate retries first. Both errors and failures count as failed. Skipped and absent cases are reported separately. Durations and failure messages are ignored.

Run the tests with `python -m unittest -v`.
