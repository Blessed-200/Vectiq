"""CANAL LABORATORIO: model C1 (``laboratorio.py``) live, alerting ONLY the owner through a separate bot.

Isolation: its own bot token (``VECTIQ_LAB_TOKEN``), its own SQLite file (``lab.sqlite``), its own player ratings.
It reads the feed states the collector already has and never touches production stakes, alerts or ledgers. Every call
from the collector is wrapped in try/except. Without the token it still records the picks on paper and sends nothing.

The chat is ``VECTIQ_LAB_CHAT`` when set; otherwise the FIRST chat that writes /start to the lab bot, once.
"""
from __future__ import annotations

import hashlib
import html
import json
import math
import os
import sqlite3
import time
from pathlib import Path

from vectiq.feed.schema import MatchState
from vectiq.notify import telegram
from vectiq.signals import jugador, laboratorio, selecta

SEED = Path(__file__).with_name("laboratorio_seed.json")
JSEED = Path(__file__).with_name("jugador_seed.json")
SSEED = Path(__file__).with_name("selecta_seed.json")
DAY_SHIFT_MS = 11 * 3600_000          # betting day starts 6 AM Cuba = 11:00 UTC
POLL_S = 30.0
STALE_MS = 24 * 3600_000
PSTAR = 0.576  # AZUL-P: umbral de probabilidad (≈106 alertas/día; fijado con la semana W50, ver lab/AZUL_MEMORIA.md)

SCHEMA = """
CREATE TABLE IF NOT EXISTS bets(
  game_id INTEGER PRIMARY KEY, ts_ms INTEGER, players TEXT, league TEXT, k INTEGER, sets TEXT, side TEXT, line REAL,
  price REAL, prob REAL, ev REAL, model TEXT, sent INTEGER DEFAULT 0, final_total INTEGER, result TEXT, pnl REAL);
CREATE TABLE IF NOT EXISTS pbets(
  game_id INTEGER PRIMARY KEY, ts_ms INTEGER, players TEXT, league TEXT, k INTEGER, sets TEXT, side TEXT, line REAL,
  price REAL, prob REAL, ev REAL, model TEXT, sent INTEGER DEFAULT 0, final_total INTEGER, result TEXT, pnl REAL, same_blue INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS players(name TEXT PRIMARY KEY, w REAL, s REAL, t INTEGER);
CREATE TABLE IF NOT EXISTS games(game_id INTEGER PRIMARY KEY, ts_ms INTEGER, state TEXT);
CREATE TABLE IF NOT EXISTS kv(k TEXT PRIMARY KEY, v TEXT);
CREATE TABLE IF NOT EXISTS jbets(
  game_id INTEGER PRIMARY KEY, ts_ms INTEGER, player TEXT, pl INTEGER, side TEXT, line REAL, price REAL, prob REAL,
  ev REAL, sent INTEGER DEFAULT 0, points INTEGER, result TEXT, pnl REAL);
CREATE TABLE IF NOT EXISTS sbets(
  game_id INTEGER PRIMARY KEY, ts_ms INTEGER, players TEXT, side TEXT, line REAL, price REAL, prob REAL, ev REAL,
  sent INTEGER DEFAULT 0, final_total INTEGER, result TEXT, pnl REAL);
CREATE TABLE IF NOT EXISTS sratings(name TEXT PRIMARY KEY, v REAL);
CREATE TABLE IF NOT EXISTS shist(name TEXT, t INTEGER, resid REAL);
CREATE TABLE IF NOT EXISTS sgames(game_id INTEGER PRIMARY KEY, ts_ms INTEGER, state TEXT);
CREATE TABLE IF NOT EXISTS jratings(k TEXT PRIMARY KEY, w REAL, s REAL, t INTEGER);
CREATE TABLE IF NOT EXISTS jgames(game_id INTEGER PRIMARY KEY, ts_ms INTEGER, state TEXT);
"""


def _cuba(ts_ms: int) -> str:
    return time.strftime("%H:%M", time.gmtime(ts_ms / 1000 - 5 * 3600))


def ladder_rows(s: MatchState) -> list[tuple[float, float, float, bool]]:
    """Same ladder as the research extraction: match total, both sides, a rung is blocked when either side is."""
    by: dict[float, dict] = {}
    for q in s.quotes:
        if q.scope == "match" and q.market == "total" and q.line is not None and q.price > 1.0:
            by.setdefault(float(q.line), {})[q.selection] = (q.price, q.blocked)
    return sorted((ln, v["over"][0], v["under"][0], v["over"][1] or v["under"][1])
                  for ln, v in by.items() if "over" in v and "under" in v)


TIERS = ((0.60, "A+", "🟢", 2.0), (0.58, "A", "🟡", 1.5), (0.54, "B", "⚪", 1.0), (0.0, "C", "🔻", 0.5))


def tier_of(p: float) -> tuple[str, str, float]:
    """Nivel de la alerta azul según la probabilidad del propio modelo (calibrado: pendiente ≈ 1 en 3 semanas de prueba)
    y multiplicador de apuesta sugerido. No cambia qué alertas se envían, solo las etiqueta."""
    for lo, name, icon, mult in TIERS:
        if p >= lo:
            return name, icon, mult
    return TIERS[-1][1], TIERS[-1][2], TIERS[-1][3]


class LabLive:
    def __init__(self, path: Path | str, token: str | None = None, chat_id: str | None = None,
                 model: laboratorio.Model | None = None, send=None, updates=None, jmodel: jugador.Model | None = None,
                 smodel: selecta.Model | None = None) -> None:
        self.path = Path(path)
        self.token = token if token is not None else os.environ.get("VECTIQ_LAB_TOKEN") or None
        self.env_chat = chat_id if chat_id is not None else os.environ.get("VECTIQ_LAB_CHAT") or None
        self.model = model or laboratorio.Model.load()
        self.jmodel = jmodel or jugador.Model.load()
        self.smodel = smodel or selecta.Model.load()
        self._send_fn = send or (lambda txt, chat: telegram.send_alert(txt, token=self.token, chat_id=chat))
        self._updates_fn = updates or (lambda offset: telegram.get_updates(offset, token=self.token))
        self._polled = 0.0
        self.db: sqlite3.Connection | None = None
        self.reopen()

    # -- state ---------------------------------------------------------------------------------
    def reopen(self) -> None:
        if self.db is not None:
            self.db.close()
        self.db = sqlite3.connect(self.path, timeout=10)
        self.db.executescript(SCHEMA)
        self.core = laboratorio.Core()
        self.core.players = {n: [w, s, t] for n, w, s, t in self.db.execute("SELECT name,w,s,t FROM players")}
        if not self.core.players and SEED.exists():
            self.core.players = json.loads(SEED.read_text(encoding="utf-8"))
            self.db.executemany("INSERT OR REPLACE INTO players VALUES(?,?,?,?)",
                                [(n, *v) for n, v in self.core.players.items()])
        for gid, state in self.db.execute("SELECT game_id,state FROM games"):
            g = json.loads(state)
            self.core.games[gid] = g
        self.jcore = jugador.Core({k: [w, v, t] for k, w, v, t in self.db.execute("SELECT k,w,s,t FROM jratings")})
        if not self.jcore.r and JSEED.exists():
            self.jcore.r = json.loads(JSEED.read_text(encoding="utf-8"))
            self.db.executemany("INSERT OR REPLACE INTO jratings VALUES(?,?,?,?)", [(k, *v) for k, v in self.jcore.r.items()])
        self.sel = selecta.Tracker(dict(self.db.execute("SELECT name,v FROM sratings")))
        if not self.sel.theta and SSEED.exists():
            self.sel.theta = json.loads(SSEED.read_text(encoding="utf-8"))
            self.db.executemany("INSERT OR REPLACE INTO sratings VALUES(?,?)", list(self.sel.theta.items()))
        for name, t, resid in self.db.execute("SELECT name,t,resid FROM shist ORDER BY t"):
            self.sel.hist.setdefault(name, []).append((t, resid))
        for gid, ts, state in self.db.execute("SELECT game_id,ts_ms,state FROM sgames"):
            g = json.loads(state)
            op = (*g["op"][:4], tuple(tuple(x) for x in g["op"][4]))
            self.sel.games[gid] = dict(g, op=op, recent=[(ts, op)])
        self.db.commit()

    def flush(self) -> None:
        self.db.commit()

    def _kv(self, key: str, value: str | None = None) -> str | None:
        if value is not None:
            self.db.execute("INSERT OR REPLACE INTO kv VALUES(?,?)", (key, value))
            self.db.commit()
            return value
        row = self.db.execute("SELECT v FROM kv WHERE k=?", (key,)).fetchone()
        return row[0] if row else None

    def _mask(self) -> int:
        return int.from_bytes(hashlib.sha256(f"lab-chat:{self.token}".encode()).digest()[:7], "big")

    def chat(self) -> str | None:
        """lab.sqlite is uploaded to a public release, so the chat id is stored masked with a key made from the token."""
        if self.env_chat:
            return self.env_chat
        v = self._kv("chat")
        return str(int(v) ^ self._mask()) if v and self.token else None

    def _send(self, text: str) -> bool:
        chat = self.chat()
        if not (self.token and chat):
            return False
        try:
            return self._send_fn(text, chat) is not None
        except Exception:  # noqa: BLE001 - a Telegram hiccup must not stop the collector
            return False

    # -- live path -----------------------------------------------------------------------------
    def observe(self, s: MatchState) -> dict | None:
        """One live-list state. Returns the bet opened, if any."""
        if "Masters" not in f"{s.league_en or ''} {s.league or ''}":
            return None
        t = int(s.fetched_ms)
        self.observe_player(s, t)
        self.observe_market(s, t)
        rows = self.core.snapshot(s.game_id, t, s.live, list(s.sets), ladder_rows(s), s.league or s.league_en, s.home, s.away)
        g = self.core.games.get(s.game_id)
        if not rows:
            return None
        self.observe_selecta(s, t, rows)
        self.db.execute("INSERT OR REPLACE INTO games VALUES(?,?,?)", (s.game_id, t, json.dumps(g, ensure_ascii=False)))
        pick = self.model.pick(rows)
        pp = self.model.pick(rows, pmin=PSTAR)
        had = self.db.execute("SELECT 1 FROM bets WHERE game_id=?", (s.game_id,)).fetchone()
        blue = None
        if pick is not None and not had:
            self.db.execute("INSERT INTO bets(game_id,ts_ms,players,league,k,sets,side,line,price,prob,ev,model) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                            (s.game_id, t, f"{s.home} vs {s.away}", s.league, pick["k"], pick["sets"], pick["side"],
                             pick["line"], pick["price"], pick["p"], pick["ev"], self.model.version))
            self.db.commit()
            also = pp is not None and (pp["side"], pp["line"]) == (pick["side"], pick["line"])
            if self._send(self.message(s, pick, also_p=also)):
                self.db.execute("UPDATE bets SET sent=1 WHERE game_id=?", (s.game_id,))
            blue = pick
        self._observe_p(s, t, pp)
        self.db.commit()
        return blue

    def _observe_p(self, s: MatchState, t: int, pp: dict | None) -> None:
        """AZUL-P: misma azul, pero cruza el partido por probabilidad (puede esperar a un set posterior)."""
        if pp is None or self.db.execute("SELECT 1 FROM pbets WHERE game_id=?", (s.game_id,)).fetchone():
            return
        b = self.db.execute("SELECT side,line FROM bets WHERE game_id=?", (s.game_id,)).fetchone()
        same = int(b is not None and (b[0], b[1]) == (pp["side"], pp["line"]))
        self.db.execute("INSERT INTO pbets(game_id,ts_ms,players,league,k,sets,side,line,price,prob,ev,model,same_blue) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
                        (s.game_id, t, f"{s.home} vs {s.away}", s.league, pp["k"], pp["sets"], pp["side"], pp["line"],
                         pp["price"], pp["p"], pp["ev"], self.model.version + "-P", same))
        self.db.commit()
        # si es la misma apuesta que la azul ya enviada, no se repite el mensaje (la azul la marcó con 🔷)
        if not same and self._send(self.message(s, pp, tag="AZUL-P")):
            self.db.execute("UPDATE pbets SET sent=1 WHERE game_id=?", (s.game_id,))

    # -- PRUEBA SELECTA: point-by-point model + the other markets, few stricter alerts ---------------
    def observe_market(self, s: MatchState, t: int) -> None:
        """Keep the first and the last-minute states of every market of the match (needed before any pick)."""
        league = s.league or s.league_en or ""
        if "China" in league or "Super" in league:
            return
        state = selecta.market_state((q.group, q.selection, q.line, q.price, q.blocked) for q in s.quotes
                                     if q.scope == "match" and q.group in (1, 2, 15, 62, 17))
        before = self.sel.games.get(s.game_id)
        had = before is not None and before["ph"] is not None
        self.sel.observe(s.game_id, t, state, s.home, s.away, sum(a + b for a, b in s.sets))
        g = self.sel.games[s.game_id]
        if before is None or (not had and g["ph"] is not None):
            saved = {k: v for k, v in g.items() if k != "recent"}
            self.db.execute("INSERT OR REPLACE INTO sgames VALUES(?,?,?)", (s.game_id, t, json.dumps(saved, ensure_ascii=False)))

    def observe_selecta(self, s: MatchState, t: int, rows: list[dict]) -> dict | None:
        gid = s.game_id
        t0 = self._kv("sel_t0") or self._kv("sel_t0", str(t))
        if t - int(t0) < 6 * 3600_000:            # warm-up: the day history (rest, form) starts empty at deployment
            return None
        if gid not in self.sel.games or self.db.execute("SELECT 1 FROM sbets WHERE game_id=?", (gid,)).fetchone():
            return None
        g, ctx, best = self.sel.games[gid], self.sel.context(gid, t), None
        for r in rows:
            micro = selecta.vector(r["side"], r["line"], t, *ctx)
            p = self.smodel.prob(self.smodel.features(r, 0.5 if g["ph"] is None else g["ph"], g["diff"], micro))
            ev = p * r["price"] - 1
            if ev >= self.smodel.threshold and (best is None or ev > best["ev"]):
                best = dict(r, p=p, ev=ev)
        if best is None:
            return None
        self.db.execute("INSERT INTO sbets(game_id,ts_ms,players,side,line,price,prob,ev) VALUES(?,?,?,?,?,?,?,?)",
                        (gid, t, f"{s.home} vs {s.away}", best["side"], best["line"], best["price"], best["p"], best["ev"]))
        self.db.commit()
        text = "⭐ <b>PRUEBA SELECTA</b> · pocas y más exigentes\n" + self.message(s, best, tier=False).replace("<b>LAB · ", "<b>")
        floor = math.ceil((1 + self.smodel.threshold) / best["p"] * 100) / 100
        text = text.split("Acierto estimado")[0] + (
            f"Acierto estimado {best['p'] * 100:.0f} % · no tomar por debajo de {floor:.2f} ni con otra línea\n"
            f"Si hay otra alerta de este partido, cuentan como UNA sola apuesta. Hora Cuba {_cuba(t)}")
        if self._send(text):
            self.db.execute("UPDATE sbets SET sent=1 WHERE game_id=?", (gid,))
            self.db.commit()
        return best

    def final_selecta(self, game_id: int, total: int, sets, now: int) -> None:
        g = self.sel.final(game_id, list(sets or []), now)
        if g is not None:
            for name in (g["home"], g["away"]):
                self.db.execute("INSERT OR REPLACE INTO sratings VALUES(?,?)", (name, self.sel.theta[name]))
                self.db.execute("INSERT INTO shist VALUES(?,?,?)", (name, now, self.sel.hist[name][-1][1]))
            self.db.execute("DELETE FROM sgames WHERE game_id=?", (game_id,))
        row = self.db.execute("SELECT side,line,price FROM sbets WHERE game_id=? AND result IS NULL", (game_id,)).fetchone()
        if row:
            side, line, price = row
            result = "P" if total == line else ("W" if (total < line) == (side == "under") else "L")
            pnl = 0.0 if result == "P" else (price - 1 if result == "W" else -1.0)
            self.db.execute("UPDATE sbets SET final_total=?, result=?, pnl=? WHERE game_id=?", (total, result, pnl, game_id))

    # -- PRUEBA: each player's total points, pre-match --------------------------------------------
    def observe_player(self, s: MatchState, t: int) -> dict | None:
        """First pre-match state of a match that quotes a player total. One alert per match at most."""
        league = s.league or s.league_en or ""
        if "China" in league or "Super" in league or any(s.sets_won) or any(a + b for a, b in s.sets):
            return None
        quotes = [q for q in s.quotes if q.scope == "match"]
        if not any(q.group in (15, 62) for q in quotes):
            return None
        if self.db.execute("SELECT 1 FROM jgames WHERE game_id=?", (s.game_id,)).fetchone():
            return None
        lad = jugador.ladders((q.group, q.selection, q.line, q.price, q.blocked) for q in quotes)
        lines = {pl: lad[g][0][0] for pl, g in ((1, 15), (2, 62)) if lad.get(g)}
        state = {"lines": lines, "home": s.home, "away": s.away}
        self.db.execute("INSERT INTO jgames VALUES(?,?,?)", (s.game_id, t, json.dumps(state, ensure_ascii=False)))
        pick = self.jmodel.pick(self.jcore.rows(t, lad, league, s.home, s.away))
        if pick is None:
            self.db.commit()
            return None
        self.db.execute("INSERT OR IGNORE INTO jbets(game_id,ts_ms,player,pl,side,line,price,prob,ev) VALUES(?,?,?,?,?,?,?,?,?)",
                        (s.game_id, t, pick["player"], pick["pl"], pick["side"], pick["line"], pick["price"], pick["p"], pick["ev"]))
        self.db.commit()
        side = "MENOS DE" if pick["side"] == "under" else "MÁS DE"
        floor = math.ceil((1 + self.jmodel.threshold) / pick["p"] * 100) / 100
        text = (f"🧪 <b>PRUEBA JUGADOR · <code>{html.escape(pick['player'])}</code></b>\n"
                f"<b>{side} {pick['line']:g} puntos DEL JUGADOR @ {pick['price']:.2f}</b>\n"
                f"<code>{html.escape(s.home)}</code> vs <code>{html.escape(s.away)}</code> · {html.escape(league)}\n"
                f"Antes de empezar · acierto estimado {pick['p'] * 100:.0f} % · no tomar por debajo de {floor:.2f} ni con otra línea\n"
                f"Si hay otra alerta de este partido, cuentan como UNA sola apuesta. Hora Cuba {_cuba(t)}")
        if self._send(text):
            self.db.execute("UPDATE jbets SET sent=1 WHERE game_id=?", (s.game_id,))
            self.db.commit()
        return pick

    def final_player(self, game_id: int, sets, now: int) -> None:
        row = self.db.execute("SELECT state FROM jgames WHERE game_id=?", (game_id,)).fetchone()
        if not row or not sets:
            return
        g = json.loads(row[0])
        if not g:                                       # already settled
            return
        points = (sum(a for a, _ in sets), sum(b for _, b in sets))
        for k in self.jcore.update(g["lines"], points, g["home"], g["away"], now):
            self.db.execute("INSERT OR REPLACE INTO jratings VALUES(?,?,?,?)", (k, *self.jcore.r[k]))
        self.db.execute("UPDATE jgames SET state='{}' WHERE game_id=?", (game_id,))
        bet = self.db.execute("SELECT pl,side,line,price FROM jbets WHERE game_id=? AND result IS NULL", (game_id,)).fetchone()
        if bet:
            pl, side, line, price = bet
            got = points[pl - 1]
            result = "P" if got == line else ("W" if (got < line) == (side == "under") else "L")
            pnl = 0.0 if result == "P" else (price - 1 if result == "W" else -1.0)
            self.db.execute("UPDATE jbets SET points=?, result=?, pnl=? WHERE game_id=?", (got, result, pnl, game_id))

    def message(self, s: MatchState, p: dict, tier: bool = True, tag: str = "LAB", also_p: bool = False) -> str:
        side = "MENOS DE" if p["side"] == "under" else "MÁS DE"
        when = "antes de empezar" if p["k"] == 0 else f"tras {p['k']} set(s): {p['sets'].replace(';', ' · ')}"
        floor = math.ceil((1 + self.model.threshold) / p["p"] * 100) / 100
        nivel = ""
        if tier:
            name, icon, mult = tier_of(p["p"])
            nivel = f"{icon} <b>NIVEL {name}</b> · apuesta x{mult:g}\n"
        marca = "🔷 también AZUL-P\n" if also_p else ""
        return (nivel + marca + f"<b>{tag} · {side} {p['line']:g} puntos @ {p['price']:.2f}</b>\n"
                f"<code>{html.escape(s.home)}</code> vs <code>{html.escape(s.away)}</code>\n{html.escape(s.league or '')} · {when}\n"
                f"Acierto estimado {p['p'] * 100:.0f} % · no tomar por debajo de {floor:.2f} ni con otra línea\n"
                f"Hora Cuba {_cuba(p['t'])}")

    def final(self, game_id: int, total: int, sets=None) -> None:
        now = int(time.time() * 1000)
        self.final_player(game_id, sets, now)
        self.final_selecta(game_id, total, sets, now)
        g = self.core.games.get(game_id)
        if g is not None:
            self.core.final(game_id, total, now)
            for name in (g["home"], g["away"]):
                self.db.execute("INSERT OR REPLACE INTO players VALUES(?,?,?,?)", (name, *self.core.players[name]))
            self.db.execute("DELETE FROM games WHERE game_id=?", (game_id,))
        row = self.db.execute("SELECT side,line,price FROM bets WHERE game_id=? AND result IS NULL", (game_id,)).fetchone()
        if row:
            side, line, price = row
            won = total < line if side == "under" else total > line
            result = "P" if total == line else ("W" if won else "L")
            pnl = 0.0 if result == "P" else (price - 1 if result == "W" else -1.0)
            self.db.execute("UPDATE bets SET final_total=?, result=?, pnl=? WHERE game_id=?", (total, result, pnl, game_id))
        rowp = self.db.execute("SELECT side,line,price FROM pbets WHERE game_id=? AND result IS NULL", (game_id,)).fetchone()
        if rowp:
            side, line, price = rowp
            won = total < line if side == "under" else total > line
            result = "P" if total == line else ("W" if won else "L")
            pnl = 0.0 if result == "P" else (price - 1 if result == "W" else -1.0)
            self.db.execute("UPDATE pbets SET final_total=?, result=?, pnl=? WHERE game_id=?", (total, result, pnl, game_id))
        self.db.commit()

    # -- commands and daily report -------------------------------------------------------------
    def summary(self, since_ms: int = 0, until_ms: int = 2**62, table: str = "bets") -> dict:
        table = table if table in ("jbets", "sbets", "pbets") else "bets"
        rows = self.db.execute(f"SELECT result,pnl FROM {table} WHERE ts_ms>=? AND ts_ms<?", (since_ms, until_ms)).fetchall()
        done = [r for r in rows if r[0] in ("W", "L")]
        won = sum(r[0] == "W" for r in done)
        return {"alerts": len(rows), "settled": len(done), "won": won, "lost": len(done) - won,
                "units": round(sum(r[1] for r in done), 2)}

    def tier_summary(self) -> str:
        rows = self.db.execute("SELECT prob,result,pnl FROM bets WHERE result IN ('W','L')").fetchall()
        out, w_units, w_staked = [], 0.0, 0.0
        for lo, name, icon, mult in TIERS:
            hi = next((t[0] for t in reversed(TIERS) if t[0] > lo), 9.0)
            x = [r for r in rows if lo <= r[0] < hi]
            if not x:
                continue
            won = sum(r[1] == "W" for r in x)
            out.append(f"{icon} {name}: {len(x)} · acierto {100 * won / len(x):.0f} % · {sum(r[2] for r in x):+.1f} u")
            w_units += mult * sum(r[2] for r in x)
            w_staked += mult * len(x)
        if not out:
            return ""
        return "<b>LAB por nivel</b> (A+ ≥60 %, A 58–60, B 54–58, C <54, probabilidad del modelo)\n" + "\n".join(out) + \
            f"\nCon la escalera x2 / x1.5 / x1 / x0.5: {w_units:+.1f} u sobre {w_staked:.0f} u apostadas"

    def report(self, title: str, m: dict) -> str:
        hit = f"{100 * m['won'] / m['settled']:.0f} %" if m["settled"] else "-"
        return (f"<b>LAB · {title}</b>\nAlertas {m['alerts']} · liquidadas {m['settled']} · ganadas {m['won']} · "
                f"perdidas {m['lost']} · acierto {hit}\nResultado {m['units']:+.2f} unidades (todas las alertas, 1 unidad cada una)")

    def tick(self, now_s: float) -> None:
        now_ms = int(now_s * 1000)
        day = (now_ms - DAY_SHIFT_MS) // 86_400_000
        last = self._kv("day")
        if last != str(day):
            self._kv("day", str(day))
            if last is not None:
                start = int(last) * 86_400_000 + DAY_SHIFT_MS
                m = self.summary(start, start + 86_400_000)
                if m["alerts"]:
                    self._send(self.report("resumen del día", m))
                j = self.summary(start, start + 86_400_000, "jbets")
                if j["alerts"]:
                    self._send(self.report("PRUEBA JUGADOR, resumen del día", j))
                x = self.summary(start, start + 86_400_000, "sbets")
                if x["alerts"]:
                    self._send(self.report("⭐ SELECTA, resumen del día", x))
                pq = self.summary(start, start + 86_400_000, "pbets")
                if pq["alerts"]:
                    self._send(self.report("🔷 AZUL-P, resumen del día", pq))
            for gid, ts in self.db.execute("SELECT game_id,ts_ms FROM games").fetchall():
                if now_ms - ts > STALE_MS:
                    self.core.games.pop(gid, None)
                    self.db.execute("DELETE FROM games WHERE game_id=?", (gid,))
            self.db.execute("DELETE FROM jgames WHERE ts_ms<?", (now_ms - 3 * STALE_MS,))
            for (gid,) in self.db.execute("SELECT game_id FROM sgames WHERE ts_ms<?", (now_ms - STALE_MS,)).fetchall():
                self.sel.games.pop(gid, None)
            self.db.execute("DELETE FROM sgames WHERE ts_ms<?", (now_ms - STALE_MS,))
            self.db.execute("DELETE FROM shist WHERE t<?", (now_ms - 2 * STALE_MS,))
            self.db.commit()
        if self.token and now_s - self._polled >= POLL_S:
            self._polled = now_s
            self._poll()

    def _poll(self) -> None:
        offset = self._kv("offset")
        for u in self._updates_fn(int(offset) if offset else None):
            self._kv("offset", str(u["update_id"] + 1))
            msg = u.get("message") or {}
            chat = str((msg.get("chat") or {}).get("id") or "")
            text = (msg.get("text") or "").strip().lower()
            if not chat:
                continue
            if text.startswith("/start") and self.chat() is None and (msg.get("chat") or {}).get("type") == "private":
                self._kv("chat", str(int(chat) ^ self._mask()))
                self._send("<b>LAB activado.</b> Este canal es solo tuyo. Escribe /resumen para ver cómo va.")
            elif text.startswith("/resumen") and chat == self.chat():
                self._send(self.report("desde el inicio", self.summary()))
                ts = self.tier_summary()
                if ts:
                    self._send(ts)
                self._send(self.report("PRUEBA JUGADOR, desde el inicio", self.summary(table="jbets")))
                self._send(self.report("🔷 AZUL-P, desde el inicio", self.summary(table="pbets")))
                self._send(self.report("⭐ SELECTA, desde el inicio", self.summary(table="sbets")))
