"""SELECTA (PRUEBA): the blue candidates re-priced with an exact point-by-point model plus what the house's OTHER markets,
its line movement and the players' day look like at that instant. Few, stricter alerts. Same code trains and runs."""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np

from vectiq.signals.laboratorio import centre_of

MODEL_FILE = Path(__file__).with_name("selecta_modelo.json")
NM = 20
OUT = [(11, b) for b in range(10)] + [(b, 11) for b in range(10)] + [(12 + k, 10 + k) for k in range(12)] + [(10 + k, 12 + k) for k in range(12)]
OIDX = {o: i for i, o in enumerate(OUT)}
MU = np.linspace(-2, 2, 81)
NP = 300


def set_index(a: int, b: int) -> int:
    return OIDX.get((a, b), OIDX[(11, 9) if a > b else (9, 11)])


class PointModel:
    """Point probability per match (uncertain) -> exact set scores with deuce -> best of 7 by dynamic programming."""

    def __init__(self, sigma: float, b_house: float, b_hist: float, tau: float) -> None:
        from math import comb
        x, w = np.polynomial.hermite_e.hermegauss(9)
        w = w / w.sum()

        def probs(p):
            q = 1 - p
            r = [comb(10 + b, b) * p ** 11 * q ** b for b in range(10)] + [comb(10 + b, b) * q ** 11 * p ** b for b in range(10)]
            deu = comb(20, 10) * (p * q) ** 10
            r += [deu * (2 * p * q) ** k * p * p for k in range(12)] + [deu * (2 * p * q) ** k * q * q for k in range(12)]
            r = np.array(r).T
            return r / r.sum(-1, keepdims=True)

        S = sum(wi * probs(1 / (1 + np.exp(-(MU + sigma * xi)))) for xi, wi in zip(x, w))
        self.logS = np.log(S + 1e-300)
        self.b_house, self.b_hist, self.tau = b_house, b_hist, tau
        home_wins = np.array([a > b for a, b in OUT])
        points = [a + b for a, b in OUT]
        V, win = {}, {}
        ph = S[:, home_wins].sum(1)
        for i in range(4, -1, -1):
            for j in range(4, -1, -1):
                if i == 4 and j == 4:
                    continue
                a = np.zeros((len(MU), NP))
                if i == 4 or j == 4:
                    a[:, 0] = 1
                    win[i, j] = np.full(len(MU), float(i == 4))
                else:
                    for o, s in enumerate(points):
                        n = V[(i + 1, j) if home_wins[o] else (i, j + 1)]
                        a[:, s:] += S[:, o:o + 1] * n[:, :NP - s]
                    win[i, j] = ph * win[i + 1, j] + (1 - ph) * win[i, j + 1]
                V[i, j] = a
        self.cdf = {k: v.cumsum(1) for k, v in V.items()}
        self.win = win[0, 0]

    def p_under(self, house_home: float, hist_diff: float, done, line: float) -> float:
        mean = self.b_house * np.interp(house_home, self.win, MU) + self.b_hist * hist_diff
        lp = -0.5 * ((MU - mean) / self.tau) ** 2
        for a, b in done:
            lp = lp + self.logS[:, set_index(a, b)]
        w = np.exp(lp - lp.max())
        w /= w.sum()
        i = sum(a > b for a, b in done)
        j = len(done) - i
        n = int(math.floor(line - sum(a + b for a, b in done)))
        if n < 0 or i >= 4 or j >= 4:
            return 0.0
        return float(w @ self.cdf[i, j][:, min(n, NP - 1)])


def market_state(quotes):
    """quotes = (group, selection, line, price, blocked) -> (p home wins, |handicap|, home line, away line, total ladder)."""
    m: dict = {}
    for g, sel, line, price, blocked in quotes:
        if blocked or not price or price <= 1:
            continue
        m.setdefault(g, {}).setdefault(line, {})[sel] = price

    def devig(u, o):
        return round((1 / u) / (1 / u + 1 / o), 4)

    def lad(g):
        return tuple(sorted((p, devig(v["under"], v["over"])) for p, v in m.get(g, {}).items()
                            if p is not None and "over" in v and "under" in v))

    def main(rungs):
        return min(rungs, key=lambda x: abs(x[1] - .5))[0] if rungs else None

    w = m.get(1, {}).get(None, {})
    pw = devig(w["home"], w["away"]) if "home" in w and "away" in w else None
    hc = [(abs(p or 0), abs(devig(v["home"], v["away"]) - .5)) for p, v in m.get(2, {}).items() if "home" in v and "away" in v]
    return (pw, min(hc, key=lambda x: x[1])[0] if hc else None, main(lad(15)), main(lad(62)), lad(17))


def centre(lad):
    return centre_of([a for a, _ in lad], [b for _, b in lad]) if lad else None


def vector(side, line, t, now, old, op, played, rest, form) -> list[float]:
    """The 20 micro signals. ``now``/``old``(60 s ago)/``op``(first seen) are market_state tuples."""
    sg = 1 if side == "under" else -1
    c, co, c6 = centre(now[4]), centre(op[4]), centre(old[4])
    strength = lambda x: abs(x[0] - .5) if x[0] is not None else None
    s, s6, so = strength(now), strength(old), strength(op)

    def side_p(state):
        d = dict(state[4])
        return None if line not in d else (d[line] if sg == 1 else 1 - d[line])

    p, p6, p0 = side_p(now), side_p(old), side_p(op)
    p1, p2 = now[2], now[3]
    f = [s, None if s is None or so is None else s - so, None if s is None or s6 is None else s - s6, now[1],
         None if c is None or co is None else sg * (c - co), None if c is None or c6 is None else sg * (c - c6),
         None if p is None or p6 is None else p - p6, None if p is None or p0 is None else p - p0, float(p0 is None),
         None if p1 is None or p2 is None or c is None else sg * (p1 + p2 - c), None if p1 is None or p2 is None else abs(p1 - p2),
         len(now[4]), played, float(np.log1p(rest)), sg * form, sg * played, None if s is None else sg * s,
         None if now[1] is None else sg * now[1], sg * math.sin((t / 3600000 - 5) * math.pi / 12),
         sg * math.cos((t / 3600000 - 5) * math.pi / 12)]
    return [0.0 if x is None else x for x in f]


class Model:
    def __init__(self, spec: dict) -> None:
        self.spec, self.threshold = spec, spec["threshold"]
        self.points = PointModel(**spec["pp"])
        self.mu, self.sd, self.coef = (np.array(spec[k]) for k in ("mu", "sd", "coef"))

    @classmethod
    def load(cls, path: Path = MODEL_FILE) -> "Model":
        return cls(json.loads(Path(path).read_text(encoding="utf-8")))

    def features(self, row, house_home, hist_diff, micro) -> np.ndarray:
        done = [tuple(map(int, x.split("-"))) for x in row["sets"].split(";")] if row["sets"] else []
        u = self.points.p_under(house_home, hist_diff, done, row["line"])
        q = min(max(u if row["side"] == "under" else 1 - u, .005), .995)
        z = math.log(q / (1 - q))
        return np.array([*row["x"], z, z - row["x"][0], *micro])

    def prob(self, v: np.ndarray) -> float:
        z = self.spec["intercept"] + float(self.coef @ ((v - self.mu) / self.sd))
        return 1 / (1 + math.exp(-z))


class Tracker:
    """Live memory: first and recent market states of each match, today's finished matches and point ratings."""

    def __init__(self, theta: dict | None = None) -> None:
        self.theta: dict[str, float] = theta or {}
        self.games: dict[int, dict] = {}
        self.hist: dict[str, list] = {}

    def observe(self, gid, t, state, home, away, points) -> None:
        g = self.games.get(gid)
        if g is None:
            g = self.games[gid] = {"op": state, "recent": [(t, state)], "home": home, "away": away,
                                   "ph": None, "diff": self.theta.get(home, 0.0) - self.theta.get(away, 0.0)}
        if g["ph"] is None and points == 0 and state[0] is not None:
            g["ph"] = state[0]
        r = g["recent"]
        if r[-1][1] != state:
            r.append((t, state))
        while len(r) > 1 and r[1][0] <= t - 60000:
            r.pop(0)

    def context(self, gid, t):
        """(now, 60 s ago, first, matches already played today by both, minutes rested, day form)."""
        g = self.games[gid]
        r = g["recent"]
        old = next((s for tt, s in reversed(r) if tt <= t - 60000), g["op"])
        day = (t - 11 * 3600000) // 86400000
        played, rest, form = 0, [], []
        for name in (g["home"], g["away"]):
            prev = [h for h in self.hist.get(name, []) if h[0] < t and (h[0] - 11 * 3600000) // 86400000 == day]
            played += len(prev)
            form += [h[1] for h in prev if h[1] is not None]
            if prev:
                rest.append((t - prev[-1][0]) / 60000)
        return r[-1][1], old, g["op"], played, min(rest) if rest else 600, sum(form) / (len(form) + 2)

    def final(self, gid, sets, t) -> dict | None:
        g = self.games.pop(gid, None)
        if g is None or not sets:
            return None
        pts_h = sum(a for a, _ in sets)
        share = pts_h / sum(a + b for a, b in sets)
        err = math.log(share / (1 - share)) - (self.theta.get(g["home"], 0.0) - self.theta.get(g["away"], 0.0))
        self.theta[g["home"]] = self.theta.get(g["home"], 0.0) + 0.06 * err
        self.theta[g["away"]] = self.theta.get(g["away"], 0.0) - 0.06 * err
        c = centre(g["op"][4])
        resid = sum(a + b for a, b in sets) - c if c else None
        for name in (g["home"], g["away"]):
            self.hist[name] = (self.hist.get(name, []) + [(t, resid)])[-12:]
        return g
