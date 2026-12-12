# Contributing a ledger or an engine

Start with [the independent replay checklist](https://github.com/minikwave/heatwave-denominator-kit/issues/1). A single regression or a documented accounting difference is useful.

1. Copy the header from `reference-run/trades.csv`. For each window, supply all four IDs. Keep the same signal date, cutoff date and future bar count. Use a single engine name for your adapter. The checker filters other engine names.
2. Use `True` for a closed trade with an exit and percentage P&L. Accepted closed statuses are `closed`, `time_exit` and `take_profit`. For `open` or `censored`, use `False` and leave exit and P&L blank. Include the entry in every row.
3. Run `python check_ledger.py my.csv --engine MyEngine`. Price tolerance is 0.0001 and P&L tolerance is 0.0051 percentage points. A change in the sign of P&L, including zero, always counts as a difference.
4. Run `python -m unittest -v test_ledger`. If changing an engine, run the full pinned comparison and check its own native statistics. Keep reference changes separate and explain the provenance.
5. Include the engine version, accounting rule, invocation and first divergent dataset, window and trade in the PR. Have someone else reproduce it. Use redistributable synthetic data and no credentials, private source or account records.

The public kit replays a recorded Heatwave baseline by default. It does not submit orders. These samples cannot establish a strategy's performance.
