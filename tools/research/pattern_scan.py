"""Pre-registered state patterns of the Under on Masters (docs/EXPLORACION_PATRONES.md).

    python tools/research/pattern_scan.py --results <lab results dir: stages/matches/calibra_market .parquet> \
        --ledger-dir <dir with calibra.sqlite> [--eval-from YYYY-MM-DD]

For every match and set break (k) it takes the ladder rung closest to the book's centre, bets the Under and reports ROI by state.
Finals missing on the tape are recovered from the ledgers (they are long matches: tape-only finals inflate the Under by ~5 pts).
"""
from __future__ import annotations

import argparse
import json
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd


def centre_of(ladder: str) -> float:
    """Line where the no-vig P(Under) crosses 0.5 (linear fit of the logit over the ladder)."""
    try:
        rows = sorted(json.loads(ladder))
    except (TypeError, ValueError):
        return float("nan")
    if len(rows) < 2:
        return float("nan")
    ln, ov, un = (np.array(c, dtype=float) for c in zip(*rows))
    pu = (1 / un) / ((1 / un) + (1 / ov))
    a, b = np.polyfit(ln, np.log(pu / (1 - pu)), 1)
    return -b / a if a > 0 else float("nan")


def build(results: Path, ledger: Path) -> pd.DataFrame:
    st = pd.read_parquet(results / "stages.parquet")
    m = pd.read_parquet(results / "matches.parquet")[["gid", "final", "sets"]].rename(columns={"sets": "fsets"})
    cal = pd.read_parquet(results / "calibra_market.parquet").dropna(subset=["final"]).groupby("gid").final.max()
    led = pd.read_sql("SELECT game_id gid, MAX(final) final FROM mkt WHERE final IS NOT NULL GROUP BY game_id", sqlite3.connect(ledger / "calibra.sqlite")).set_index("gid").final
    m["final"] = m.final.fillna(m.gid.map(cal)).fillna(m.gid.map(led))
    st = st.merge(m[["gid", "final"]], on="gid", how="left").sort_values(["gid", "k"])
    st["centre"] = [centre_of(x) for x in st.lad]
    st = st[(st.centre > 85) & (st.centre < 135)].copy()
    sets = st.ss.map(lambda s: json.loads(s) if isinstance(s, str) else [])
    st["mean_abs_mar"] = sets.map(lambda S: np.mean([abs(a - b) for a, b in S]) if S else np.nan)
    st["hand0"] = st.groupby("gid").hand.transform("first")
    st["absh0"] = st.hand0.abs()
    st["centre0"] = st.groupby("gid").centre.transform("first")
    st["dayn"] = ((st.ts / 1000 - 10 * 3600) // 86400).astype(int)
    rows = []
    for r in st.itertuples(index=False):
        try:
            ladder = json.loads(r.lad)
        except (TypeError, ValueError):
            continue
        if not ladder or not np.isfinite(r.final):
            continue
        line, ov, un = min(ladder, key=lambda x: abs(x[0] - r.centre))
        u = (un - 1) if r.final < line else (-1.0 if r.final > line else 0.0)
        rows.append((r.gid, r.k, r.dayn, u, r.mean_abs_mar, r.lead, r.absh0, r.centre0))
    return pd.DataFrame(rows, columns=["gid", "k", "dayn", "u", "mean_abs_mar", "lead", "absh0", "centre0"])


def roi_ci(x: pd.DataFrame, rng, n=1500):
    g = x.groupby("dayn").u.agg(["sum", "count"])
    s, c = g["sum"].values, g["count"].values
    b = [s[i].sum() / c[i].sum() for i in (rng.integers(0, len(s), len(s)) for _ in range(n))]
    return x.u.mean() * 100, *np.percentile(b, [2.5, 97.5]) * 100, len(x)


def diff_ci(a: pd.DataFrame, b: pd.DataFrame, rng, n=1500):
    days = sorted(set(a.dayn) | set(b.dayn))
    ga, gb = a.groupby("dayn").u.agg(["sum", "count"]).reindex(days).fillna(0), b.groupby("dayn").u.agg(["sum", "count"]).reindex(days).fillna(0)
    out = []
    for _ in range(n):
        i = rng.integers(0, len(days), len(days))
        out.append(ga["sum"].values[i].sum() / max(ga["count"].values[i].sum(), 1) - gb["sum"].values[i].sum() / max(gb["count"].values[i].sum(), 1))
    return (a.u.mean() - b.u.mean()) * 100, *np.percentile(out, [2.5, 97.5]) * 100


def report(d: pd.DataFrame, eval_from: str | None) -> None:
    rng = np.random.default_rng(0)
    if eval_from:
        d = d[d.dayn >= int((pd.Timestamp(eval_from, tz="UTC").timestamp() - 10 * 3600) // 86400)]
    print(f"matches x set breaks with a recovered final: {len(d)}; Under near-centre ROI {d.u.mean() * 100:+.1f} %")
    tests = [
        ("P1 k=1: first set one-sided (mean margin >= 5) minus close (<= 2)", d[(d.k == 1) & (d.mean_abs_mar >= 5)], d[(d.k == 1) & (d.mean_abs_mar <= 2)], 6.0),
        ("P2 k=2: leading 2-0 minus level 1-1", d[(d.k == 2) & (d.lead == 2)], d[(d.k == 2) & (d.lead == 0)], 3.0),
        ("P3 k=2,3: |pre-match handicap| < 5.5 minus >= 5.5", d[d.k.isin([2, 3]) & (d.absh0 < 5.5)], d[d.k.isin([2, 3]) & (d.absh0 >= 5.5)], 3.0),
        ("P4 k=0: pre-match centre >= 109 minus < 109", d[(d.k == 0) & (d.centre0 >= 109)], d[(d.k == 0) & (d.centre0 < 109)], 3.0),
    ]
    for name, a, b, thr in tests:
        if len(a) < 100 or len(b) < 100:
            print(f"{name}: not enough data (n={len(a)}/{len(b)})")
            continue
        est, lo, hi = diff_ci(a, b, rng)
        print(f"{name}: {est:+.1f} pts [{lo:+.1f}, {hi:+.1f}] (n={len(a)}/{len(b)}); pass if >= {thr:+.1f} and CI95 low > 0 -> {'PASS' if est >= thr and lo > 0 else 'fail'}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--results", type=Path, required=True)
    ap.add_argument("--ledger-dir", type=Path, required=True)
    ap.add_argument("--eval-from")
    a = ap.parse_args()
    report(build(a.results, a.ledger_dir), a.eval_from)


if __name__ == "__main__":
    main()
