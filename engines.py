"""Backtesting.py and optional native Heatwave adapters."""
import warnings
from backtesting import Backtest, Strategy

from settings import BARRIER, ENTRIES, HORIZON


class ScheduledLongs(Strategy):
    def init(self):
        pass

    def next(self):
        bar = len(self.data) - 1
        # Market sells offset the oldest longs at the decision close (FIFO).
        # Remove their bracket orders after observing the expiry bar.
        expiring = [t for t in self.trades if bar == t.entry_bar + HORIZON]
        for trade in expiring:
            trade.sl = None
            trade.tp = None
        if expiring:
            self.sell(size=len(expiring))
        if bar in ENTRIES:
            price = self.data.Close[-1]
            self.buy(size=1, sl=price * (1 - BARRIER / 100),
                     tp=price * (1 + BARRIER / 100), tag=ENTRIES[bar])


def run_heatwave(frame):
    from packages.backtest.outcome import calculate_trade_outcome, OutcomeEngine
    from packages.chart_core.context import AnalysisContext

    prices = frame.rename(columns=str.lower)
    context = AnalysisContext("fixture", "fixture", "1d", prices, len(prices) - 1, 1)
    config = dict(max_holding_bars=HORIZON, fee_bps=0, slippage_bps=0,
                  stop_pct=BARRIER, take_profit_pct=BARRIER)
    rows, cases = {}, []
    for idx, tag in ENTRIES.items():
        out = calculate_trade_outcome(prices, idx, config)
        pnl = out["pnl_pct"]
        rows[tag] = (out["exit_reason"], out["entry"], out["exit"] if out["mature"] else None, pnl)
        cases.append(dict(idx=idx, mature=out["mature"], censored=out["censored"],
                          return_pct=pnl, positive=pnl is not None and pnl > 0,
                          max_gain_pct=out["mfe_pct"], max_drawdown_pct=out["mae_pct"]))
    stats = OutcomeEngine().summarize(context, cases, horizon=HORIZON)
    wins = sum(c["mature"] and c["positive"] for c in cases)
    return rows, dict(wins=wins, denominator=stats["case_count"], win_rate_pct=round(stats["positive_rate"] * 100, 2))


def run_backtesting(frame, finalize):
    bt = Backtest(frame, ScheduledLongs, cash=100_000, spread=0, commission=0,
                  trade_on_close=True, hedging=False, exclusive_orders=False, finalize_trades=finalize)
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", message="Some trades remain open at the end.*", category=UserWarning)
        stats = bt.run()
    closed = stats["_trades"]
    rows = {}
    for t in closed.itertuples():
        assert t.Size == 1 and t.Tag in ENTRIES.values()
        assert ENTRIES[int(t.EntryBar)] == t.Tag and t.Tag not in rows
        rows[t.Tag] = ("closed", float(t.EntryPrice), float(t.ExitPrice), round(100 * t.ReturnPct, 4))
    for t in stats["_strategy"].trades:
        assert ENTRIES[t.entry_bar] == t.tag and t.tag not in rows
        rows[t.tag] = ("open", float(t.entry_price), None, None)
    assert set(rows) == set(ENTRIES.values())
    return rows, dict(wins=int((closed.PnL > 0).sum()), denominator=int(stats["# Trades"]),
                      win_rate_pct=round(float(stats["Win Rate [%]"]), 2))
