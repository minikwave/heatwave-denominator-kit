"""Small, transparent benchmark for the kit's scheduled long positions only."""
from math import isfinite

from settings import BARRIER, ENTRIES, HORIZON


def settle(bars, signal):
    entry = bars[signal][2]
    stop, target = entry * (100 - BARRIER) / 100, entry * (100 + BARRIER) / 100
    for elapsed, (low, high, close) in enumerate(bars[signal+1:signal+1+HORIZON], 1):
        if low <= stop and high >= target:
            raise ValueError("ambiguous intrabar order")
        if low <= stop:
            return "stop_loss", entry, stop, -float(BARRIER)
        if high >= target:
            return "take_profit", entry, target, float(BARRIER)
        if elapsed == HORIZON:
            return "time_exit", entry, close, 100 * (close - entry) / entry
    return "censored", entry, None, None


def replay(frame, cutoff):
    if type(cutoff) is not int or not max(ENTRIES) <= cutoff < len(frame):
        raise ValueError("invalid cutoff")
    prefix = frame.iloc[:cutoff + 1]
    if not prefix.index.is_unique or not prefix.index.is_monotonic_increasing or prefix.index.hasnans:
        raise ValueError("invalid clock")
    bars = list(prefix[["Low", "High", "Close"]].itertuples(index=False, name=None))
    for low, high, close in bars:
        if not all(isfinite(x) and x > 0 for x in (low, high, close)) or not low <= close <= high:
            raise ValueError("invalid bar")
    fills = {tag: settle(bars, idx) for idx, tag in ENTRIES.items()}
    closed = [pnl for _, _, _, pnl in fills.values() if pnl is not None]
    wins = sum(pnl > 0 for pnl in closed)
    return fills, dict(wins=wins, denominator=len(closed),
                       win_rate_pct=100 * wins / len(closed) if closed else None)
