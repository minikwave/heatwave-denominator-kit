# Trade denominator replay · synthetic-v0.1.0-rc.1

Preview for independent review. Use Python 3.12 or 3.13 with the standard library.
Extract the ZIP to a new directory and run the commands there.

```sh
python -B demo.py
python -B demo.py --export review-01
python -B check_bundle.py review-01/candidate.csv review-01/inputs.json --engine "Bar replay"
```

The second command requires a fresh directory and saves the exact ledger, settings
and result.json. A match returns zero. The third command only reads the saved pair.

| Window | Counted IDs | Winning IDs | Wins / counted |
| --- | --- | --- | --- |
| controlled early_cut | A B C | A C | 2/3 |
| controlled cut | A B C | A C | 2/3 |
| controlled extended | A B C D | A C D | 3/4 |
| flat extended | A B C D | none | 0/4 |

## What runs here

The public bar model computes 16 trades directly from the controlled price series
and a constant price of 100. Signals use offsets 1, 7, 14 and 15. Enter at the
signal close. Stop at a 6% loss, take a 6% gain, or exit after four future bars.
Fees and slippage are zero. An unfinished trade stays outside both counts.
Breakeven counts as closed and earns no win. The model rejects a bar that hits
both barriers. The comparison reads 16 previously recorded Heatwave rows.
The archive has no broker dependency or live Heatwave connection.

Inspect D on January 18. It has two future bars. Counting a forced exit here
changes the denominator from three to four. Inspect A in the flat window.
Counting zero as a win changes the numerator without changing membership.

## Source and limits

This MIT preview includes the kit's controlled fixture, a generated flat series,
and the controlled and flat Heatwave reference results from the public repository.
It omits market-price series, broker libraries, private source and runtime settings
from deployment environments. These examples measure accounting behavior only.
The SHA256SUMS file lists each payload member. Verify the entire ZIP using the
digest obtained separately from the maintainer before executing any code.
File agreement alone cannot identify the author.

## Independent replay

Record the archive digest, operating system, Python version, the four ID sets and
the earliest difference. For a separate implementation, derive the ledger from
the input prices before inspecting the recorded rows. Include only the synthetic
rows and rules. Follow the [review checklist](https://github.com/minikwave/heatwave-denominator-kit/issues/1).
A second human review remains open.
