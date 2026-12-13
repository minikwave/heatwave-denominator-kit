# Trade denominator conformance kit

This kit checks which of four trades each engine includes in its win rate at a fixed cutoff. It also checks entry and exit prices, return, the number of winners, and the effect of a flat trade. All amounts and trade IDs can be inspected in the output CSV.

| Accounting rule changed | Wins before → after | Counted before → after | Change in win rate |
| --- | ---: | ---: | ---: |
| Include forced liquidation, controlled prices (Jan 18) | 2 → 2 | 3 → 4 | 66.67% → 50% |
| Include forced liquidation, GOOG (Sep 13, 2004) | 0 → 1 | 2 → 4 | 0% → 25% |
| Count breakeven as a win, four flat trades | 0 → 4 | 4 → 4 | 0% → 100% |

Forced liquidation can change both counts. Backtrader's breakeven rule changes only the numerator. [All rule changes, including added trade IDs](reference-run/effects.csv) · [Trade ledger](reference-run/trades.csv)

## Synthetic preview for a second reviewer

Run `python -B demo.py` to recalculate the four synthetic windows using Python 3.12 or 3.13.
[Portable guide and known results](PORTABLE.md) · [Release checklist](CONTRIBUTING.md#synthetic-preview).
The preview uses only standard-library modules and excludes market data.

## Check a CSV in a minute

Use Python 3.13 and only the standard library. This checks a ledger that already exists. The full broker rerun is below.

```sh
python check_ledger.py reference-run/trades.csv --engine Backtesting.py
python -m unittest -v test_ledger
```

To try a new engine, use the same header as [trades.csv](reference-run/trades.csv) and include four trades A through D for each of the seven dataset/window pairs. Run `python check_ledger.py my.csv --engine MyEngine`. The default reference is recorded Heatwave with strictly positive wins. Use `--flat-is-win` for a candidate that counts zero P&L as a win. To match the recorded Backtrader convention, select `--reference Backtrader --flat-is-win`. Select `--reference "Backtesting.py finalize"` for the forced-close reference.

The JSON output lists included and winning IDs under both rules. Compare by ID even if the rates match. Exit codes are 0 for agreement, 1 for differences and 2 for invalid input. The checker reconstructs counts from the trade ledger and the chosen rule. Validating an engine's own summary statistics still requires a native adapter.

[Contribution guide](CONTRIBUTING.md) · [Open tasks](https://github.com/minikwave/heatwave-denominator-kit/issues/1)

## Run from a clean checkout

Unzip the kit, open a terminal in its directory, and use Python 3.13. On Linux or macOS run the following commands.

```sh
python3.13 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python compare.py --out results
```

On Windows PowerShell use the following commands.

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe compare.py --out results
```

The initial installation downloads the dependencies. The comparison then runs offline. No credentials, broker account, or private checkout are required. Success prints `PASS: 35 comparisons, 140 trade observations; Heatwave=recorded`. A mismatch exits with a nonzero status. This makes the last command suitable for a CI test step.

## What runs

Backtrader 1.9.78.123 and Backtesting.py 0.6.5 run their brokers on your machine. Backtesting.py runs once with default end-of-data handling and once with forced liquidation. The portable mode reads the Heatwave decisions from `observed.json`, recorded with the native Heatwave functions. `manifest.json` pins the normalized reference and price hashes. The GOOG data comes from the installed version of Backtesting.py. The kit contains no private Heatwave source.

Teams with access to Heatwave commit `9520f07a6d2ad51b64463fa29e48b173198db182` can run the third implementation live. Use the same interpreter as above:

```sh
.venv/bin/python compare.py --heatwave /path/to/heatwave --out live-results
```

The runner checks the three calculation files' fingerprints before importing them. The final message then reports `Heatwave=live`. The supplied `reference-run/` contains the three-engine results from that mode.

## Trading conventions

- A, B, C, D are one-unit long trades opened at the closes of bars 1, 7, 14, 15 (zero-based). Each has a four-subsequent-bar horizon, 6% stop loss, 6% take profit, and zero fees and slippage.
- The controlled and GOOG datasets each use three cutoffs at indices 16, 17 and 20. Every engine sees the same price prefix for each run. GOOG uses the first 21 daily bars bundled with Backtesting.py. A flat-price control repeats the last cutoff with all OHLC prices set to 100.
- Backtrader uses close-price market entries, separate trade IDs, and paired stop and limit orders that can act on the first subsequent bar. Its native TradeAnalyzer provides the closed and won counts. Backtesting.py uses market-on-close entries and the broker's native trade statistics. The forced-liquidation variant may count a position that has not reached its horizon or either price barrier.
- Heatwave classifies the trade as observed once its barrier is hit or its horizon is complete. A trade can therefore be counted before four subsequent bars are available. Backtesting.py and Backtrader both exclude positions that are still open in the baseline configuration.
- In these fixtures, a closed trade's entry and exit prices must agree within 0.0001 price units and return within 0.0051 percentage points. Heatwave rounds returns to two decimal places. The kit also checks trade membership exactly.

## Check the results

| Dataset / cutoff | Counted trades in Heatwave, Backtesting.py default and Backtrader | Winning trades with positive P&L | Forced-liquidation result in Backtesting.py |
| --- | --- | ---: | ---: |
| Controlled, index 16 or 17 | A, B, C | 2/3 | 2/4 |
| Controlled, index 20 | A, B, C, D | 3/4 | 3/4 |
| GOOG, 2004-09-13 | A, B | 0/2 | 1/4 |
| GOOG, 2004-09-14 or 2004-09-17 | A, B, C, D | 2/4 | 2/4 |
| Flat control, index 20 | A, B, C, D | 0/4 | 0/4 |

`results/summary.json` reports native winners, strictly profitable winners, breakeven count and the IDs in the denominator. On flat prices, Heatwave and Backtesting.py report zero native winners. Backtrader counts zero P&L as a win and reports four. `results/trades.csv` identifies the trades behind each ratio. The sample compares accounting rules for these fixtures and cannot establish strategy performance.

[Backtrader TradeAnalyzer](https://github.com/mementum/backtrader/blob/master/backtrader/analyzers/tradeanalyzer.py) · [Backtesting.py 0.6.5](https://github.com/kernc/backtesting.py/tree/767746127e75dc1fe99bc72a3e75fe2637ceef60) · [GOOG fixture](https://github.com/kernc/backtesting.py/blob/767746127e75dc1fe99bc72a3e75fe2637ceef60/backtesting/test/GOOG.csv)

### Inspect a fill from the price prefix

`python check_ledger.py results/trades.csv --engine "Bar replay"` checks all 28 observations
in the new benchmark against the saved Heatwave ledger. Run `python -m unittest -v test_replay`
to change post-cutoff prices and exercise malformed clocks. The historical reference-run files
keep their four original profiles.

This small internal benchmark reads scheduled signals and price bars only. Each one-unit long
enters at the signal close. The following four bars can hit a 6% barrier. For this fixture
fills use the exact barrier price, time exits use the fourth close and fees and slippage are zero.
Ambiguous double touches raise an error. An unfinished trade stays outside the denominator.
A flat close counts only in the denominator. There is no forced liquidation. This calculation
does not model gap fills or serve as independent third-party validation.

### Submit only redistributable synthetic rows

Export one engine's 16 rows for the three controlled cutoffs and the flat control. Keep the
trades.csv header. The default still requires all seven windows. Use these commands to compare
membership twice and inspect the first affected trade in reference-file order.

```sh
python check_ledger.py synthetic.csv --engine External --synthetic
python check_ledger.py synthetic.csv --engine External --synthetic --reference "Backtesting.py finalize"
```

Exit 0 means full agreement in the selected scope, 1 means differences, and 2 means invalid input.
A strict engine that leaves incomplete positions open should differ from the finalized profile
first on controlled / early_cut / D. With --flat-is-win the first win-only change is flat / A.
Check scope, dataset, window, trade ID and the counted flags before comparing percentages.
Do not submit a private engine, real account identifiers or market data with this example.

## Replaying a pair of synthetic files

Run `python check_bundle.py candidate.csv inputs.json --engine Example` with the standard library. See `test_bundle.py` for an executable example. Send only the 16 synthetic rows for a single engine and the matching `denominator-inputs.v1` JSON. Keep the CSV bytes unchanged during transfer. Input price files normalize CRLF to LF before hashing.

The contract in `check_bundle.py` specifies zero fees and slippage, four future bars, 6% barriers, strict positive wins, no end liquidation and zero-based signal and cutoff offsets. Export these fields from the actual adapter configuration. Never label a run with different rules as matching. Use `check_ledger.py` directly to explore other policies.

Exit 0 means all four windows match the recorded reference. Exit 1 means the trade comparison found a difference. Exit 2 means the files or settings were incompatible. The hashes check consistency only. They do not prove who ran an engine or whether it ran. This command performs no live engine runs.
