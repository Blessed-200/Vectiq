"""LABORATORIO (model C1): one streaming, causal probability model for Masters total points.

The SAME class builds the training table and prices the live feed, so there is no second implementation to drift.
It only ever sees what arrived before the call: ladders in time order, and a final score when the match ends.
No numpy, no sklearn: the fitted logistic regression is a small JSON file (``laboratorio_modelo.json``).

Features per (match, stage k = sets completed, rung, side): de-vigged price of the house, league, and, separately for
each stage, distance of the line from the opening centre, points still needed, player rating, set lead, mean set margin
and mean points per set. Player rating = decayed (15 day half life) mean of (final total - opening centre), shrunk.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

HALF_LIFE_MS = 15 * 86400 * 1000
PRIOR = 12.0
MIN_PRICE, MAX_PRICE = 1.5, 2.7
MAX_STAGE = 3
MAX_INPLAY = 4
FLAGS = ("Rusia", "Polonia", "España", "Belar", "Muj")
PER_STAGE = ("d0", "rest", "pl", "lead", "margin", "ptsset", "sign")
FEATURES = ["logit", *[f"liga_{f}" for f in FLAGS], "k", *[f"{c}_{k}" for k in range(MAX_STAGE + 1) for c in PER_STAGE]]
MODEL_FILE = Path(__file__).with_name("laboratorio_modelo.json")


def centre_of(lines, p_under) -> float:
    """Total where P(under) = 0.5, from a ladder sorted by line (monotone, linear, extrapolated at the ends)."""
    L = [float(x) for x in lines]
    p, top = [], 0.0
    for v in p_under:
        top = max(top, float(v))
        p.append(top)
    if len(L) == 1:
        return L[0]
    if p[0] >= 0.5:
        s = (p[1] - p[0]) / (L[1] - L[0]) if p[1] > p[0] else 0.06
        return L[0] - (p[0] - 0.5) / max(s, 0.02)
    if p[-1] <= 0.5:
        s = (p[-1] - p[-2]) / (L[-1] - L[-2]) if p[-1] > p[-2] else 0.06
        return L[-1] + (0.5 - p[-1]) / max(s, 0.02)
    for i in range(1, len(L)):
        if p[i] >= 0.5:
            if p[i] == p[i - 1]:
                return L[i]
            return L[i - 1] + (0.5 - p[i - 1]) / (p[i] - p[i - 1]) * (L[i] - L[i - 1])
    return L[-1]


def done_sets(sets) -> list[tuple[int, int]]:
    return [(a, b) for a, b in sets if max(a, b) >= 11 and abs(a - b) >= 2]


class Core:
    def __init__(self) -> None:
        self.players: dict[str, list[float]] = {}   # name -> [weight, weighted residual, last ms]
        self.games: dict[int, dict] = {}

    def rating(self, name: str, t: float) -> float:
        s = self.players.get(name)
        if not s:
            return 0.0
        d = 0.5 ** (max(t - s[2], 0.0) / HALF_LIFE_MS)
        return s[1] * d / (s[0] * d + PRIOR)

    def snapshot(self, gid: int, t: float, live: bool, sets, ladder, league: str, home: str, away: str) -> list[dict]:
        """Candidate rows of this state. ``ladder`` = [(line, over, under, blocked)]. Each (match, stage) only once."""
        if "China" in league or "Super" in league:
            return []
        comp = done_sets(sets)
        k = len(comp)
        inplay = sum(sets[-1]) if len(sets) > k else 0
        g = self.games.get(gid)
        if k > MAX_STAGE or inplay > MAX_INPLAY or (k > 0 and not live):
            return []
        if g is not None and k in g["seen"]:
            return []
        lad = sorted((x[0], x[1], x[2]) for x in ladder if not x[3] and x[1] > 1 and x[2] > 1)
        if len(lad) < 2:
            return []
        if g is None:
            if k != 0:          # opening centre never seen (bot started mid match): stay out
                return []
            c0 = centre_of([x[0] for x in lad], [(1 / u) / (1 / u + 1 / o) for _, o, u in lad])
            g = self.games[gid] = {"c0": c0, "home": home, "away": away, "league": league, "seen": []}
        g["seen"].append(k)
        pl = self.rating(g["home"], t) + self.rating(g["away"], t)
        pts = sum(a + b for a, b in comp)
        won = sum(a > b for a, b in comp)
        margin = sum(abs(a - b) for a, b in comp) / k if k else 0.0
        ptsset = pts / k if k else 0.0
        rows = []
        for line, over, under in lad:
            imp = (1 / under) / (1 / under + 1 / over)
            for side, price, pr in (("under", under, imp), ("over", over, 1 - imp)):
                if not MIN_PRICE <= price <= MAX_PRICE:
                    continue
                sg = 1.0 if side == "under" else -1.0
                x = [math.log(pr / (1 - pr)), *[sg * (f in g["league"]) for f in FLAGS], float(k)]
                per = [sg * (line - g["c0"]), sg * (line - pts), sg * pl, sg * abs(won - (k - won)), sg * margin,
                       sg * ptsset, sg]
                for st in range(MAX_STAGE + 1):
                    x += per if st == k else [0.0] * len(per)
                rows.append(dict(gid=gid, t=t, k=k, side=side, line=line, price=price, imp=pr, pl=pl, x=x,
                                 sets=";".join(f"{a}-{b}" for a, b in comp), league=g["league"],
                                 home=g["home"], away=g["away"]))
        return rows

    def final(self, gid: int, total: float, t: float) -> None:
        """A match ended: update both players. Unknown matches are ignored."""
        g = self.games.pop(gid, None)
        if g is None:
            return
        res = total - g["c0"]
        for name in (g["home"], g["away"]):
            s = self.players.get(name)
            d = 0.5 ** (max(t - s[2], 0.0) / HALF_LIFE_MS) if s else 0.0
            self.players[name] = [(s[0] * d if s else 0.0) + 1.0, (s[1] * d if s else 0.0) + res, t]


class Model:
    """Frozen logistic regression plus the alert rule: first stage of a match whose best EV reaches the threshold."""

    def __init__(self, spec: dict) -> None:
        self.mu, self.sd = spec["mu"], spec["sd"]
        self.coef, self.b0 = spec["coef"], spec["intercept"]
        self.threshold = spec["threshold"]
        self.version = spec.get("version", "C1")
        if spec.get("features") != FEATURES:
            raise ValueError("model file does not match the feature code")

    @classmethod
    def load(cls, path: Path = MODEL_FILE) -> "Model":
        return cls(json.loads(Path(path).read_text(encoding="utf-8")))

    def prob(self, x) -> float:
        z = self.b0 + sum(c * (v - m) / s for c, v, m, s in zip(self.coef, x, self.mu, self.sd))
        return 1.0 / (1.0 + math.exp(-z))

    def pick(self, rows: list[dict], pmin: float = 0.0) -> dict | None:
        """pmin > 0: política 'p-primero' (AZUL-P): además del suelo de EV exige probabilidad >= pmin."""
        best = None
        for r in rows:
            p = self.prob(r["x"])
            ev = p * r["price"] - 1
            if ev >= self.threshold and p >= pmin and (best is None or ev > best["ev"]):
                best = dict(r, p=p, ev=ev)
        return best
