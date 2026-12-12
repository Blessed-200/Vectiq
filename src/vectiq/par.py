"""PAR strategy: bet "total points of the set is EVEN" (group 22, T183) in point-set sports.

The house pays EVEN ~2.3-2.5 (and ODD ~1.55) in every set market while the even total is 58-64 % likely (rally model + 45 days of
official results, docs/PLAN_04_12.md "Paridad por set").  This module only evaluates a GetGameZip payload; it never places anything.
"""
from __future__ import annotations

import re
from functools import lru_cache
from typing import Any

MIN_PRICE = 2.0
SETS = (1, 2)                      # pre-match offered sets (set 3+ only open once the match is running)
# sports where the even probability is computed from the rally model: (points to win a set, hard cap)
RALLY = {10: (11, 40), 16: (21, 30)}
# empirical even rates elsewhere (official results, sets 1-2): volleyball VCA/CBV 58-59 %, NFL/3x3/1x1 cyber 58-62 %
FLAT = {6: 0.58, 91: 0.58, 115: 0.60}
NAMES = {10: "🏓 Tenis de mesa", 16: "🏸 Bádminton", 6: "🏐 Voleibol", 91: "🏀 Basket cyber", 115: "🏈 Fútbol americano cyber"}


@lru_cache(maxsize=None)
def _dist(p: float, tgt: int, cap: int) -> dict[tuple[int, int], float]:
    """Exact final score distribution of a rally-point set (win by 2, hard cap)."""
    def term(a: int, b: int) -> bool:
        return a >= cap or b >= cap or ((a >= tgt or b >= tgt) and abs(a - b) >= 2)
    f: dict[tuple[int, int], float] = {(0, 0): 1.0}
    out: dict[tuple[int, int], float] = {}
    for n in range(0, 2 * cap + 1):
        for a in range(0, min(n, cap) + 1):
            b = n - a
            if b > cap or (a, b) not in f:
                continue
            pr = f[(a, b)]
            if term(a, b):
                out[(a, b)] = pr
                continue
            f[(a + 1, b)] = f.get((a + 1, b), 0.0) + pr * p
            f[(a, b + 1)] = f.get((a, b + 1), 0.0) + pr * (1 - p)
    return out


@lru_cache(maxsize=None)
def _table(sport: int) -> list[tuple[float, float]]:
    """[(P(stronger side wins the set), P(total even))] for rally p = 0.50 ... 0.80."""
    tgt, cap = RALLY[sport]
    rows = []
    for i in range(0, 31):
        p = 0.5 + i / 100
        d = _dist(round(p, 4), tgt, cap)
        win = sum(v for (a, b), v in d.items() if a > b)
        even = sum(v for (a, b), v in d.items() if (a + b) % 2 == 0)
        rows.append((win, even))
    return rows


def p_even(sport: int, q_set: float | None) -> float | None:
    """P(set total even) given the stronger side's set-win probability (None = unknown -> balanced match)."""
    if sport in RALLY:
        q = max(0.5, q_set if q_set is not None else 0.5)
        if q < 0.5:
            q = 1 - q
        rows = _table(sport)
        for (w0, e0), (w1, e1) in zip(rows, rows[1:]):
            if w0 <= q <= w1:
                return e0 + (e1 - e0) * (q - w0) / max(w1 - w0, 1e-9)
        return rows[-1][1]
    return FLAT.get(sport)


def _set_no(sg: dict[str, Any]) -> int | None:
    m = re.search(r"\d+", sg.get("PN") or "")
    return int(m[0]) if m else None


def evaluate(game: dict[str, Any], sport: int, min_price: float = MIN_PRICE) -> list[dict[str, Any]]:
    """Open EVEN quotes of sets 1-2 of a pre-match GetGameZip `Value`, each with its estimated probability and EV."""
    out, q1 = [], None
    for sg in game.get("SG") or []:
        k = _set_no(sg)
        if k not in SETS:
            continue
        px: dict[int, float] = {}
        for ge in sg.get("GE") or []:
            for row in ge.get("E") or []:
                for e in row if isinstance(row, list) else [row]:
                    if e.get("B") or e.get("C") is None:
                        continue
                    if ge.get("G") == 22 and e.get("T") == 183:
                        px[183] = float(e["C"])
                    if k == 1 and ge.get("G") == 1 and e.get("T") in (1, 3):
                        px[e["T"]] = float(e["C"])
        if k == 1 and 1 in px and 3 in px:
            q1 = (1 / px[1]) / (1 / px[1] + 1 / px[3])
        if 183 in px and px[183] >= min_price:
            out.append({"set": k, "price": px[183]})
    pe = p_even(sport, q1)
    for b in out:
        b["p"] = pe
        b["ev"] = (b["price"] * pe - 1) if pe else None
    return out


def format_alert(game: dict[str, Any], sport: int, bets: list[dict[str, Any]], minutes: float) -> str:
    lg = game.get("LE") or game.get("L") or ""
    lines = [f"🅿️ <b>PAR</b> · {NAMES.get(sport, sport)} · {lg}",
             f"<b>{game.get('O1')}</b> vs <b>{game.get('O2')}</b> · empieza en {minutes:.0f} min"]
    for b in bets:
        extra = f" · prob ≈{b['p']*100:.0f}% · EV {b['ev']*100:+.0f}%" if b.get("p") else ""
        lines.append(f"Set {b['set']}: <b>Total PAR @{b['price']:.2f}</b>{extra}")
    lines.append("Mercado: el set → Total par/impar → PAR · stake plano 1 u · verificación")
    return "\n".join(lines)
