import unittest
from pathlib import Path

import pandas as pd

from bar_replay import replay, settle


class BarTests(unittest.TestCase):
    def setUp(self):
        self.data = pd.read_csv(Path(__file__).with_name("controlled.csv"), index_col="Date", parse_dates=True)

    def test_prefix(self):
        original = replay(self.data, 17)
        self.data.iloc[18:, :] = float("nan")
        self.assertEqual(replay(self.data, 17), original)
        with self.assertRaisesRegex(ValueError, "invalid bar"):
            replay(self.data, 18)

    def test_membership(self):
        fills, stats = replay(self.data, 17)
        self.assertEqual([k for k, v in fills.items() if v[-1] is not None], ["A", "B", "C"])
        self.assertEqual([k for k, v in fills.items() if (v[-1] or 0) > 0], ["A", "C"])
        self.assertEqual(fills["D"][0], "censored")
        self.assertEqual(stats["denominator"], 3)
        self.assertEqual(replay(self.data, 20)[0]["D"][0], "time_exit")

    def test_zero_cost_tie(self):
        self.data[:] = 100
        self.assertEqual(replay(self.data, 20)[1], dict(wins=0, denominator=4, win_rate_pct=0.0))

    def test_clock(self):
        for cutoff in (True, 14, 21):
            with self.assertRaises(ValueError):
                replay(self.data, cutoff)
        with self.assertRaises(ValueError):
            replay(self.data.iloc[::-1], 17)

    def test_barriers(self):
        with self.assertRaisesRegex(ValueError, "ambiguous"):
            settle([(100, 100, 100), (93, 107, 100)], 0)
        self.assertEqual(settle([(100, 100, 100), (94, 102, 100)], 0)[-1], -6)
