"""tools/research/player_study.py: the walk-forward score must recover planted player effects and never look ahead."""
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd

_spec = importlib.util.spec_from_file_location("player_study", Path(__file__).parents[1] / "tools" / "research" / "player_study.py")
ps = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ps)


def _games(days=14, per_day=300, players=40, seed=0):
    rng = np.random.default_rng(seed)
    true = rng.normal(0, 3.0, players)
    rows = []
    for day in range(days):
        for i in range(per_day):
            a, b = rng.choice(players, 2, replace=False)
            rows.append((f"p{a}", f"p{b}", day * 86400.0 + 10 * 3600 + i * 60.0, day, 109.0 + rng.normal(0, 2), true[a] + true[b] + rng.normal(0, 20), true[a] + true[b]))
    return pd.DataFrame(rows, columns=["a", "b", "t", "dayn", "centre0", "y0", "truth"])


def test_ridge_sum_recovers_planted_effects():
    d = _games(days=6)
    ix = {f"p{i}": i for i in range(40)}
    th = ps.ridge_sum(d.a.map(ix).values, d.b.map(ix).values, (d.y0 - d.y0.mean()).values, 100.0, 40)
    est = th[d.a.map(ix).values] + th[d.b.map(ix).values]
    assert np.corrcoef(est, d.truth)[0, 1] > 0.5


def test_walk_forward_orders_matches_and_does_not_look_ahead():
    d = _games()
    s = ps.walk_forward(d)
    assert len(s) > 500 and np.corrcoef(s.sc, s.truth)[0, 1] > 0.3        # the score carries the planted signal
    last = d.dayn.max()
    d2 = d.copy()
    d2.loc[d2.dayn == last, "y0"] += 500.0                                 # change only the targets of the final day
    s2 = ps.walk_forward(d2)
    key = ["a", "b", "t"]
    m = s.merge(s2, on=key, suffixes=("", "_2"))
    assert np.allclose(m.sc, m.sc_2)                                      # scores of the final day (and earlier) are unaffected
