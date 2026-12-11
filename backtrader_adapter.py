"""Run the fixed entry schedule through Backtrader's broker and analyzer."""
import math

import backtrader as bt

from settings import BARRIER, ENTRIES, HORIZON


class ScheduledLongs(bt.Strategy):
    def __init__(self):
        self.protection = {}
        self.entries = {}
        self.exits = {}
        self.closed_pnl = {}

    def next(self):
        bar = len(self.data) - 1
        for signal, orders in self.protection.items():
            if bar == signal + HORIZON and signal not in self.exits:
                for order in orders:
                    self.cancel(order)
                self.sell(size=1, tradeid=signal)
        if bar not in ENTRIES:
            return
        price = self.data.close[0]
        self.buy(size=1, tradeid=bar)
        # All three orders enter the broker queue at the signal close.
        # Activate protection on the first subsequent OHLC bar.
        stop = self.sell(size=1, tradeid=bar, exectype=bt.Order.Stop,
                         price=price * (1 - BARRIER / 100))
        target = self.sell(size=1, tradeid=bar, exectype=bt.Order.Limit,
                           price=price * (1 + BARRIER / 100), oco=stop)
        self.protection[bar] = (stop, target)

    def notify_order(self, order):
        if order.status in (order.Margin, order.Rejected, order.Expired):
            raise ValueError(f"Order {order.ref} for {order.tradeid}: {order.getstatusname()}")
        if order.status != order.Completed:
            return
        fills = self.entries if order.isbuy() else self.exits
        if order.tradeid in fills:
            raise ValueError(f"Duplicate fill for signal {order.tradeid}")
        fills[order.tradeid] = order.executed.price

    def notify_trade(self, trade):
        if trade.isclosed:
            self.closed_pnl[trade.tradeid] = trade.pnlcomm


def run_backtrader(frame):
    engine = bt.Cerebro(stdstats=False)
    engine.broker.setcash(100_000)
    engine.broker.setcommission(commission=0)
    engine.broker.set_coc(True)
    engine.adddata(bt.feeds.PandasData(dataname=frame))
    engine.addstrategy(ScheduledLongs)
    engine.addanalyzer(bt.analyzers.TradeAnalyzer, _name="trades")
    strategy, = engine.run()
    analysis = strategy.analyzers.trades.get_analysis()
    rows = {}
    if strategy.entries.keys() != ENTRIES.keys() or strategy.closed_pnl.keys() != strategy.exits.keys():
        raise AssertionError("Execution records and closed trade IDs disagree")
    for idx, tag in ENTRIES.items():
        entry = strategy.entries[idx]
        if idx not in strategy.exits:
            rows[tag] = ("open", entry, None, None)
            continue
        exit_price = strategy.exits[idx]
        pnl = strategy.closed_pnl[idx]
        if not math.isclose(exit_price - entry, pnl, abs_tol=1e-9):
            raise AssertionError(f"Trade {tag}: ledger and fill prices disagree")
        rows[tag] = ("closed", entry, exit_price, 100 * pnl / entry)
    closed = len(strategy.closed_pnl)
    if analysis.total.closed != closed or analysis.total.open != len(rows) - closed:
        raise AssertionError("Native TradeAnalyzer disagrees with the execution ledger")
    native_wins = analysis.won.total
    return rows, dict(wins=native_wins, denominator=closed, win_rate_pct=100 * native_wins / closed)
