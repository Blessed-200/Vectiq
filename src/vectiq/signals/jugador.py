"""PRUEBA: each player's total points (house groups 15 / 62), before the match starts.

One causal class for training and live. Ratings = decayed (15 d) shrunk mean of (points scored or conceded - line).
"""
from __future__ import annotations

import json
import math
from pathlib import Path

MODEL_FILE = Path(__file__).with_name("jugador_modelo.json")
HALF_MS = 15 * 86400_000
LEAGUES = ("Rusia", "Polonia", "España", "Belar", "Muj", "Argentina")


def ladders(quotes) -> dict[int, list[tuple[float, float, float]]]:
    """quotes = (group, "over"/"under", line, price, blocked) -> {group: [(line, over, under)]} for 17, 15, 62."""
    d: dict[int, dict] = {}
    for g, sel, line, price, blocked in quotes:
        if g in (17, 15, 62) and line is not None and not blocked and price and price > 1:
            d.setdefault(g, {}).setdefault(float(line), {})[sel] = price
    return {g: sorted((ln, v["over"], v["under"]) for ln, v in x.items() if "over" in v and "under" in v)
            for g, x in d.items()}


class Core:
    def __init__(self, ratings: dict | None = None) -> None:
        self.r: dict[str, list[float]] = ratings or {}

    def rating(self, key: str, t: float) -> float:
        s = self.r.get(key)
        if not s:
            return 0.0
        f = 0.5 ** ((t - s[2]) / HALF_MS)
        return s[1] * f / (s[0] * f + 8)

    def rows(self, t: float, lad: dict, league: str, home: str, away: str) -> list[dict]:
        out = []
        mt = lad.get(17)
        main = min(mt, key=lambda x: abs(x[1] - x[2]))[0] if mt else None
        for pl, g, other in ((1, 15, 62), (2, 62, 15)):
            if not lad.get(g):
                continue
            line, over, under = lad[g][0]
            me, op = (home, away) if pl == 1 else (away, home)
            imp = (1 / under) / (1 / under + 1 / over)
            gap = line - (lad[other][0][0] if lad.get(other) else line)
            for side, price, pr, sg in (("under", under, imp, 1), ("over", over, 1 - imp, -1)):
                if not 1.5 <= price <= 2.7:
                    continue
                x = [math.log(pr / (1 - pr)), sg, sg * self.rating("a|" + me, t), sg * self.rating("c|" + op, t),
                     sg * self.rating("a|" + op, t), sg * self.rating("c|" + me, t), sg * gap, sg * (line - 40),
                     sg * (main - 105 if main is not None else 0), *[sg * (k in league) for k in LEAGUES]]
                out.append(dict(pl=pl, player=me, line=line, side=side, price=price, x=x))
        return out

    def update(self, lines: dict, points: tuple[int, int], home: str, away: str, t: float) -> list[str]:
        """lines = {1: home line, 2: away line} quoted before the start; points = final points of (home, away)."""
        keys = []
        for pl, line in lines.items():
            me, op = (home, away) if int(pl) == 1 else (away, home)
            res = points[int(pl) - 1] - line
            for key in ("a|" + me, "c|" + op):
                s = self.r.get(key)
                f = 0.5 ** ((t - s[2]) / HALF_MS) if s else 0.0
                self.r[key] = [(s[0] * f if s else 0.0) + 1, (s[1] * f if s else 0.0) + res, t]
                keys.append(key)
        return keys


class Model:
    def __init__(self, spec: dict) -> None:
        self.spec, self.threshold = spec, spec["threshold"]

    @classmethod
    def load(cls, path: Path = MODEL_FILE) -> "Model":
        return cls(json.loads(Path(path).read_text(encoding="utf-8")))

    def prob(self, x) -> float:
        s = self.spec
        z = s["intercept"] + sum(c * (v - m) / d for c, v, m, d in zip(s["coef"], x, s["mu"], s["sd"]))
        return 1 / (1 + math.exp(-z))

    def pick(self, rows: list[dict]) -> dict | None:
        best = None
        for r in rows:
            p = self.prob(r["x"])
            ev = p * r["price"] - 1
            if ev >= self.threshold and (best is None or ev > best["ev"]):
                best = dict(r, p=p, ev=ev)
        return best
