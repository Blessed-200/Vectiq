"""CONJUNTA ("stc"): alerts only when independent signals AGREE on the same match and side.

Why it exists (study of 3 Dec 2026, 6.3 days of forward shadow after the rules were frozen on 26 Nov, 1,825 settled
shadow bets + 1,000 real ST3/ST5/ST0 alerts, unit stake, W = price-1, L = -1):
  ROI of a shadow-rule bet by the number c of strategies (real alerts + other rules) already on the same match AND side
  when it fires (c counts the bet itself):    c=1 +6.3 %  |  c=2 +24.2 %  |  c=3 +28.4 %  |  c=4 +36.1 %  |  c>=5 +37.1 %
  The same ladder holds in the days that were blind to the 2 Dec review (c=1 +2.8, c=2 +15.8, c=3 +24.0, c>=4 +21..24 %).
  A rule alone is almost worthless; the same rule backed by a second strategy is not. Real alerts show the same ladder
  (c=1 +13 %, c=2 +24 %, c>=4 +51..61 %).
Rules differ at c>=2 (permutation test p = 0.03): R1/R4/R37/R2 ~ +50..65 %, R3/R10/R7 ~ +35..40 %, R5/R13/R12 ~ +16..24 %.
Weights = ROI at c>=2 shrunk toward the pooled mean with n/(n+55), normalised to mean 1, clipped to [0.3, 1.6]
(weights fitted on the first 4.6 days only gave the same result out of sample: incremental ROI +25.6 % vs +21.5 % flat).

Policy (frozen 3 Dec, do not retune on forward data; formal review 4 Dec):
  * every shadow bet with c >= 2 at the moment it opens is alerted; the ones that qualify together on the same match and
    side are sent as ONE alert (heaviest rule's line and price, summed stake): same gain and drawdown, 142 alerts a day;
  * stake = BASE_PCT x weight[rule] of the bank (0.4 % x 0.52..1.47) summed over the rules of the alert, no player tilt and no repeat-match cap (the
    simulation that sized it had neither), but the portfolio brake still applies;
  * lone rule signals (c=1) are NOT alerted: they stay in the shadow book;
  * the real alerts (ST3/ST5/ST0) are untouched.
Risk (30-day block bootstrap with the "prudent" haircut: rules -32 % ROI and -3 points per bet, real alerts -3 points):
  trio alone: median drawdown 13.7 %, 5 % tail 16.9 %, 30-day gain 924 (additive %-of-bank units, theoretical);
  trio + conjunta at 0.4 %: median 15.0 %, tail 16.7 %, gain 1,486 (+61 %). Pause rules below: 300-alert ROI < -5 % or a
  day loss above 10 % of the bank (calibrated by simulation, not by a sigma rule of thumb).
Everything is paper-tracked in the ``conj`` table of sombra.sqlite; results come from the shadow bet itself.
"""
from __future__ import annotations

import os
import sqlite3

WEIGHTS: dict[str, float] = {"R1": 1.47, "R2": 1.08, "R3": 1.01, "R4": 1.33, "R5": 0.65,
                             "R7": 1.06, "R10": 0.98, "R12": 0.52, "R13": 0.72, "R37": 1.19}
BASE_PCT = float(os.environ.get("VECTIQ_STC_PCT", "0.004"))      # share of the bank per alert before the rule weight
MIN_C = int(os.environ.get("VECTIQ_STC_MIN_C", "2"))
WINDOW_MS = 60_000                 # a strategy that fired up to a minute after the bet still counts (same snapshot)
FRESH_MS = 150_000                 # a shadow bet older than this when we get to it is not alerted (stale price)
# Pause thresholds CALIBRATED on 3 Dec (block bootstrap of the alert stream in 6 h blocks, 30 days, see docs/SOMBRA.md): a first draft
# (100 alerts < -5 %, day -6 %) tripped in 100 % of the simulated months even with a real +20 % edge because the alerts are clustered.
# With the one-alert-per-match grouping (~142 alerts a day): 300 alerts < -5 %: false pause 0 % at +20 % edge, 26 % at +10 %;
# stops a zero edge in a median ~520 alerts (~3.7 days).
# Day loss 10 % of the bank: false pause <= 1 % a day at +10..20 % edge, 6 % at zero edge, 28 % at -10 % edge.
KILL_WINDOW, KILL_ROI = 300, -0.05
DAY_STOP = 0.10                    # of the bank, per Cuba day (10:00 UTC -> 10:00 UTC)
REAL_KINDS = {"bet": "st3", "st5": "st5", "st0": "st0"}          # alerts.kind -> ledger name

SCHEMA = ("CREATE TABLE IF NOT EXISTS conj(bet_id INTEGER PRIMARY KEY, ts_ms INTEGER, game_id INTEGER, rule TEXT, c INTEGER, "
          "w REAL, pct REAL, status TEXT, message_id INTEGER)")


def enabled() -> bool:
    return os.environ.get("VECTIQ_STC", "1") != "0"


def init(db: sqlite3.Connection) -> None:
    db.execute(SCHEMA)
    db.commit()


def kind_of(bet_id: int) -> str:
    """Key of this alert in the quote / user books (one match can carry several conjunta alerts)."""
    return f"stc{int(bet_id)}"


def bet_id_of(kind: str) -> int | None:
    if isinstance(kind, str) and kind.startswith("stc") and kind[3:].isdigit():
        return int(kind[3:])
    return None


def pct_for(rule: str) -> float:
    return BASE_PCT * WEIGHTS.get(rule, 0.0)


def confluence(sdb: sqlite3.Connection, bet: dict, real_dbs: dict[str, sqlite3.Connection | None], st3_db: sqlite3.Connection | None) -> tuple[int, list[str]]:
    """(c, names): this bet plus every OTHER strategy on the same match and side that fired at most a minute after it.
    Shadow rules count from their paper bet; ST3/ST5/ST0 count only if an alert was really sent (alerts table)."""
    names = [bet["rule"]]
    rows = sdb.execute("SELECT rule FROM bets WHERE game_id=? AND side=? AND rule<>? AND ts_ms<=?",
                       (bet["game_id"], bet["side"], bet["rule"], bet["ts_ms"] + WINDOW_MS)).fetchall()
    names += sorted({r[0] for r in rows})
    if st3_db is not None:
        try:
            sent = st3_db.execute("SELECT kind FROM alerts WHERE game_id=? AND ts_ms<=?", (bet["game_id"], bet["ts_ms"] + WINDOW_MS)).fetchall()
        except sqlite3.Error:
            sent = []
        for (kind,) in sent:
            name = REAL_KINDS.get(kind)
            db = real_dbs.get(name) if name else None
            if db is None:
                continue
            try:
                r = db.execute("SELECT side FROM bets WHERE game_id=? LIMIT 1", (bet["game_id"],)).fetchone()
            except sqlite3.Error:
                continue
            if r and r[0] == bet["side"]:
                names.append(name.upper())
    return len(names), names


def fresh_bets(sdb: sqlite3.Connection, gid: int, now_ms: int) -> list[dict]:
    """Shadow bets of this match that have not been looked at yet (not in ``conj``)."""
    cur = sdb.execute("SELECT id,rule,ts_ms,game_id,players,league,side,line,price FROM bets WHERE game_id=? AND id NOT IN (SELECT bet_id FROM conj)", (gid,))
    cols = ("id", "rule", "ts_ms", "game_id", "players", "league", "side", "line", "price")
    return [dict(zip(cols, r)) for r in cur.fetchall()]


def group_alerts(items: list[tuple[dict, int, list[str]]]) -> list[dict]:
    """Bets that qualify in the same look (same match, same side) become ONE alert: the heaviest rule's line and price,
    the sum of the rules' stakes (tested 3 Dec: same gain and drawdown as one alert per rule, 142 instead of 247 alerts a day).
    items: (bet, c, names).  Returns dicts: rep (bet), members (all bets), c, names, pct."""
    by: dict[str, list[tuple[dict, int, list[str]]]] = {}
    for it in items:
        by.setdefault(it[0]["side"], []).append(it)
    out = []
    for side, g in by.items():
        rep = max(g, key=lambda it: (WEIGHTS.get(it[0]["rule"], 0.0), -it[0]["id"]))
        out.append({"rep": rep[0], "members": [it[0] for it in g], "c": max(it[1] for it in g), "names": rep[2],
                    "pct": sum(pct_for(it[0]["rule"]) for it in g)})
    return out


def mark(sdb: sqlite3.Connection, bet: dict, c: int, status: str, pct: float = 0.0, message_id: int | None = None) -> None:
    sdb.execute("INSERT OR REPLACE INTO conj VALUES(?,?,?,?,?,?,?,?,?)",
                (bet["id"], bet["ts_ms"], bet["game_id"], bet["rule"], c, WEIGHTS.get(bet["rule"], 0.0), pct, status, message_id))
    sdb.commit()


def guard(sdb: sqlite3.Connection, now_s: float) -> tuple[bool, str]:
    """(alerts allowed?, reason): rolling ROI of the last KILL_WINDOW settled alerts, and the loss of the Cuba day in % of the bank."""
    rows = sdb.execute("SELECT b.pnl, b.stake FROM conj c JOIN bets b ON b.id=c.bet_id WHERE c.status='sent' AND b.result IN ('W','L') "
                       "ORDER BY b.ts_ms DESC LIMIT ?", (KILL_WINDOW,)).fetchall()
    if len(rows) >= KILL_WINDOW:
        stake = sum(r[1] for r in rows)
        if stake and sum(r[0] for r in rows) / stake < KILL_ROI:
            return False, f"ROI de las últimas {KILL_WINDOW} alertas de la conjunta por debajo de {KILL_ROI * 100:.0f} %"
    day0 = int((int((now_s - 10 * 3600) // 86400) * 86400 + 10 * 3600) * 1000)
    pnl = sdb.execute("SELECT COALESCE(SUM(c.pct * b.pnl / b.stake),0) FROM conj c JOIN bets b ON b.id=c.bet_id "
                      "WHERE c.status='sent' AND b.result IN ('W','L') AND b.ts_ms>=?", (day0,)).fetchone()[0]
    if pnl <= -DAY_STOP:
        return False, f"pérdida del día de la conjunta en el límite ({DAY_STOP * 100:.0f} % de la banca)"
    return True, ""


def summary(sdb: sqlite3.Connection) -> dict:
    """Unit results of the alerts actually sent (paper)."""
    try:
        rows = sdb.execute("SELECT b.pnl, b.stake, c.pct, c.rule FROM conj c JOIN bets b ON b.id=c.bet_id "
                           "WHERE c.status='sent' AND b.result IN ('W','L')").fetchall()
    except sqlite3.Error:
        return {"settled": 0, "roi": 0.0, "profit_pct_bank": 0.0}
    n = len(rows)
    u = [r[0] / r[1] for r in rows if r[1]]
    return {"settled": n, "roi": (sum(u) / len(u)) if u else 0.0, "profit_pct_bank": sum(r[2] * r[0] / r[1] for r in rows if r[1]) * 100}
