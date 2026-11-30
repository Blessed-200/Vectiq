"""Player study: does a pre-match player score order Masters totals? Walk-forward, no look-ahead.

    python tools/research/player_study.py --ledger-dir <dir with calibra/st2/st0/st3/st5 .sqlite> [--eval-from YYYY-MM-DD]

Target: final total points minus the book's pre-match centre (y0). Score for day D is fitted on days < D only:
    ridge(player ratings, full memory, lam=100)  +  book line level  +  rest since the player's last match
Frozen spec (docs/ESTUDIO_JUGADORES.md): RATING_LAM, SECOND_ALPHA and the three features. Do not tune on data used for a verdict;
--eval-from restricts the report to days never used when the spec was written (holdout).
"""
from __future__ import annotations

import argparse
import json
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd

RATING_LAM, SECOND_ALPHA, MIN_TRAIN, WARMUP_DAYS = 100.0, 50.0, 1500, 5
FEATURES = ("th_sum", "cen", "rest_min")
BET_KINDS = ("st0", "st3", "st5")


def load_games(ledger: Path) -> pd.DataFrame:
    """One row per match: players, pre-match centre and main-line prices, final total, start time."""
    cal = sqlite3.connect(ledger / "calibra.sqlite")
    m = pd.read_sql("SELECT game_id, k, ts_ms, league, centre, ladder, final FROM mkt", cal)
    k0 = m[m.k == 0].drop_duplicates("game_id").set_index("game_id")
    final = m.dropna(subset=["final"]).groupby("game_id").final.max()
    obs = pd.read_sql("SELECT game_id, ts_ms, data FROM obs ORDER BY k", sqlite3.connect(ledger / "st2.sqlite")).drop_duplicates("game_id")
    rows = []
    for gid, ts, raw in obs.itertuples(index=False):
        j = json.loads(raw)
        if gid in k0.index and " vs " in (j.get("players") or ""):
            a, b = (x.strip() for x in j["players"].split(" vs "))
            line = min(json.loads(k0.at[gid, "ladder"]), key=lambda r: abs(r[1] - r[2]))      # [line, over, under]
            rows.append((gid, a, b, j.get("start_ts") or ts / 1000, k0.at[gid, "centre"], line[0], line[1], line[2], final.get(gid, np.nan), k0.at[gid, "league"]))
    d = pd.DataFrame(rows, columns=["game_id", "a", "b", "t", "centre0", "L0", "ov0", "un0", "final", "league"]).sort_values("t", ignore_index=True)
    d["dayn"] = ((d.t - 10 * 3600) // 86400).astype(int)
    d["y0"] = d.final - d.centre0
    return d


def ridge_sum(ia, ib, y, lam, n):
    """theta solving y = theta[a] + theta[b] + e with ridge penalty lam."""
    g = np.zeros((n, n)); r = np.zeros(n)
    np.add.at(g, (ia, ia), 1.0); np.add.at(g, (ib, ib), 1.0); np.add.at(g, (ia, ib), 1.0); np.add.at(g, (ib, ia), 1.0)
    g[np.diag_indices(n)] += lam
    np.add.at(r, ia, y); np.add.at(r, ib, y)
    return np.linalg.solve(g, r)


def add_rest(d: pd.DataFrame) -> pd.DataFrame:
    """log minutes since each player's previous match (2000 min if none seen): the 'warm-up' feature."""
    last, rest = {}, []
    for r in d.itertuples():
        rest.append(min((r.t - last[p]) / 60 if p in last else 2000.0 for p in (r.a, r.b)))
        last[r.a] = last[r.b] = r.t
    d["rest_min"] = np.log1p(rest)
    return d


def asof_ratings(d: pd.DataFrame, n: int) -> np.ndarray:
    """th_sum of every match from a rating fitted on strictly earlier days (NaN while there is too little history)."""
    th_sum = np.full(len(d), np.nan)
    for day in d.dayn.unique():
        tr, rows = d[(d.dayn < day) & d.y0.notna()], np.where(d.dayn.values == day)[0]
        if len(tr) < 300:
            continue
        th = ridge_sum(tr.ia.values, tr.ib.values, (tr.y0 - tr.y0.mean()).values, RATING_LAM, n)
        th_sum[rows] = th[d.ia.values[rows]] + th[d.ib.values[rows]]
    return th_sum


def walk_forward(d: pd.DataFrame) -> pd.DataFrame:
    """Score (predicted total minus book centre, relative to the training mean) for every match, using earlier days only.

    Every feature is 'as of' the match day, so the second stage never trains on a rating that has seen its own target.
    """
    from sklearn.linear_model import Ridge
    ix = {p: i for i, p in enumerate(sorted(set(d.a) | set(d.b)))}
    d = add_rest(d.assign(ia=d.a.map(ix), ib=d.b.map(ix)))
    d["th_sum"] = asof_ratings(d, len(ix))
    d["cen"] = d.centre0 - d.centre0.mean()                      # constant shift only: the ridge intercept absorbs it
    d = d[d.th_sum.notna()]
    out = []
    for day in sorted(d.dayn.unique()):
        tr, te = d[(d.dayn < day) & d.y0.notna()], d[d.dayn == day]
        if len(tr) < MIN_TRAIN or day < d.dayn.min() + WARMUP_DAYS:
            continue
        m = Ridge(alpha=SECOND_ALPHA).fit(tr[list(FEATURES)], tr.y0)
        out.append(te.assign(sc=m.predict(te[list(FEATURES)]) - tr.y0.mean()))
    return pd.concat(out)


def block_ci(u: pd.Series, blocks: pd.Series, rng, n=1500):
    g = u.groupby(blocks.values).agg(["sum", "count"]); s, c = g["sum"].values, g["count"].values
    r = [s[i].sum() / c[i].sum() for i in (rng.integers(0, len(s), len(s)) for _ in range(n))]
    return np.percentile(r, [2.5, 97.5]) * 100


def logloss_gain(s: pd.DataFrame, rng, first_day: int | None = None) -> tuple[float, float, float, int]:
    """H4: log-loss gained by adding the score to the book's own no-vig probability recalibrated with intercept + slope (walk-forward by day)."""
    from sklearn.linear_model import LogisticRegression
    s = s.copy()
    pm = (1 / s.un0) / ((1 / s.un0) + (1 / s.ov0))
    s["lp"], s["y"] = np.log(pm / (1 - pm)), (s.final < s.L0).astype(int)
    gains = []
    for day in sorted(s.dayn.unique())[6:]:
        tr, te = s[s.dayn < day], s[s.dayn == day]
        if len(tr) < 800 or len(te) < 30 or (first_day is not None and day < first_day):
            continue
        pa = LogisticRegression(C=100).fit(tr[["lp"]], tr.y).predict_proba(te[["lp"]])[:, 1]
        pb = LogisticRegression(C=100).fit(tr[["lp", "sc"]], tr.y).predict_proba(te[["lp", "sc"]])[:, 1]
        ll = lambda p: -(te.y * np.log(p) + (1 - te.y) * np.log(1 - p))
        gains.append(pd.DataFrame({"dayn": day, "g": (ll(pa) - ll(pb)).values}))
    if not gains:
        return float("nan"), float("nan"), float("nan"), 0
    o = pd.concat(gains)
    g = o.groupby("dayn").g.agg(["sum", "count"])
    b = [g["sum"].values[i].sum() / g["count"].values[i].sum() for i in (rng.integers(0, len(g), len(g)) for _ in range(2000))]
    return o.g.mean(), np.percentile(b, 2.5), np.percentile(b, 97.5), len(o)


def report(s: pd.DataFrame, ledger: Path, eval_from: str | None) -> None:
    rng = np.random.default_rng(0)
    s0 = s[s.final.notna()]                       # H4 trains on every earlier day even when the report is restricted to the holdout
    cut = None
    if eval_from:
        cut = int((pd.Timestamp(eval_from, tz="UTC").timestamp() - 10 * 3600) // 86400)
        s = s[s.dayn >= cut]
    s = s[s.final.notna()].copy()
    s["uU"] = np.where(s.final < s.L0, s.un0 - 1, np.where(s.final > s.L0, -1.0, 0.0))
    s["uO"] = np.where(s.final > s.L0, s.ov0 - 1, np.where(s.final < s.L0, -1.0, 0.0))
    s["q"] = pd.qcut(s.sc.rank(method="first"), 5, labels=False) + 1
    print(f"## Pre-match main line, all matches (n={len(s)}); Q1 = lowest predicted total")
    print("| quintile | n | Under ROI % [95 % CI] | Over ROI % |\n|---|---|---|---|")
    for q, x in s.groupby("q"):
        lo, hi = block_ci(x.uU, x.dayn, rng)
        print(f"| Q{q} | {len(x)} | {x.uU.mean() * 100:+.1f} [{lo:+.1f}, {hi:+.1f}] | {x.uO.mean() * 100:+.1f} |")
    q1, q5 = s[s.q == 1], s[s.q == 5]
    print(f"\nH1 spread Q1-Q5 (Under): {(q1.uU.mean() - q5.uU.mean()) * 100:+.1f} pts")
    low = s.centre0 < 108.2
    print(f"H3 Under ROI, book centre < 108.2: {s[low].uU.mean() * 100:+.1f} % (n={low.sum()})  vs >= 108.2: {s[~low].uU.mean() * 100:+.1f} %")
    gain, lo, hi, n = logloss_gain(s0, rng, cut if eval_from else None)
    print(f"H4 log-loss gain over the recalibrated book (intercept+slope): {gain:+.5f} nats [{lo:+.5f}, {hi:+.5f}] (n={n})")
    print("\n## Real bets (paper ledgers)")
    sd = s.sc.std()
    for k in BET_KINDS:
        b = pd.read_sql("SELECT game_id, price, result, ts_ms FROM bets WHERE result IN ('W','L')", sqlite3.connect(ledger / f"{k}.sqlite")).drop_duplicates("game_id")
        b["u"] = np.where(b.result == "W", b.price - 1, -1.0)
        b = b.merge(s[["game_id", "sc", "dayn"]], on="game_id")
        if len(b) < 40:
            continue
        b["z"] = b.sc / sd
        m = np.clip(1 - 0.5 * b.z.values, 0.4, 1.6); m = m / m.mean()
        top = b.sc > b.sc.quantile(0.75)
        print(f"- {k}: n={len(b)}, ROI {b.u.mean() * 100:+.1f} %; top-score quartile {b[top].u.mean() * 100:+.1f} % vs rest {b[~top].u.mean() * 100:+.1f} %; "
              f"tilt(C=0.5) uplift {((m * b.u).sum() / m.sum() - b.u.mean()) * 100:+.2f} pts; corr(score, result) {np.corrcoef(b.sc, b.u)[0, 1]:+.3f}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--ledger-dir", type=Path, required=True)
    ap.add_argument("--eval-from", help="report only days >= this date (UTC), e.g. 2026-11-29 for the pre-registered holdout")
    a = ap.parse_args()
    report(walk_forward(load_games(a.ledger_dir)), a.ledger_dir, a.eval_from)


if __name__ == "__main__":
    main()
