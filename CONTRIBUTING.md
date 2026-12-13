# Contributing a ledger or an engine

Start with [the independent replay checklist](https://github.com/minikwave/heatwave-denominator-kit/issues/1). A single regression or a documented accounting difference is useful.

1. Copy the header from `reference-run/trades.csv`. For each window, supply all four IDs. Keep the same signal date, cutoff date and future bar count. Use a single engine name for your adapter. The checker filters other engine names.
2. Use `True` for a closed trade with an exit and percentage P&L. Accepted closed statuses are `closed`, `time_exit` and `take_profit`. For `open` or `censored`, use `False` and leave exit and P&L blank. Include the entry in every row.
3. Run `python check_ledger.py my.csv --engine MyEngine`. Price tolerance is 0.0001 and P&L tolerance is 0.0051 percentage points. A change in the sign of P&L, including zero, always counts as a difference.
4. Run `python -m unittest -v test_ledger`. If changing an engine, run the full pinned comparison and check its own native statistics. Keep reference changes separate and explain the provenance.
5. Include the engine version, accounting rule, invocation and first divergent dataset, window and trade in the PR. Have someone else reproduce it. Use redistributable synthetic data and no credentials, private source or account records.

The public kit replays a recorded Heatwave baseline by default. It does not submit orders. These samples cannot establish a strategy's performance.

## Synthetic preview

The proposed tag is `synthetic-v0.1.0-rc.1`. It identifies the synthetic subset.
The preview does not attest to a published tag or a completed independent review.
Build from the proposed commit in a clean checkout.

```sh
python -B -m unittest -v test_bundle test_ledger test_portable
python -B release_candidate.py --build synthetic-v0.1.0-rc.1.zip
python -B release_candidate.py --verify synthetic-v0.1.0-rc.1.zip
```

Verification compares the entire ZIP with a local rebuild without opening any
member. Use an independently trusted checkout. The script prints the SHA-256.
Review the allowlist, normalized text, pinned prices and recorded-row digest.
Read PORTABLE.md for compatibility, the data source and the accounting assumptions.

Before tagging, collect a second person's replay, inspect the candidate commit
and license, compare the Windows and Linux digests and confirm an unused tag name.
Record the exact commit, digest and reviewer notes with the release.
Distribute the explicit preview ZIP. Repository source archives include additional
profiles and recorded outputs outside this preview's scope.
