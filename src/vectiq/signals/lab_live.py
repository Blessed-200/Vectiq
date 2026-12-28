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
import logging
import math
import os
import sqlite3
import time
from pathlib import Path

from vectiq.feed.schema import MatchState
from vectiq.notify import telegram
from vectiq.signals import herramienta, jugador, laboratorio, selecta
from vectiq.signals.herramienta import TIERS, tier_of  # noqa: F401  (se reexportan: la escalera vive en herramienta.py)

log = logging.getLogger(__name__)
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
CREATE TABLE IF NOT EXISTS hbets(
  id INTEGER PRIMARY KEY AUTOINCREMENT, game_id INTEGER, ts_ms INTEGER, rule TEXT, players TEXT, league TEXT, k INTEGER,
  sets TEXT, inplay INTEGER, side TEXT, line REAL, price REAL, prob REAL, psel REAL, nth INTEGER, mult REAL, status TEXT,
  sent INTEGER DEFAULT 0, final_total INTEGER, result TEXT, pnl REAL);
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


class LabLive:
    def __init__(self, path: Path | str, token: str | None = None, chat_id: str | None = None,
                 model: laboratorio.Model | None = None, send=None, updates=None, jmodel: jugador.Model | None = None,
                 smodel: selecta.Model | None = None, legacy_send: bool = False) -> None:
        self.legacy_send = legacy_send          # azul / AZUL-P / SELECTA / JUGADOR siguen registrando en papel, pero ya no avisan
        self.pending: list[tuple] = []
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
        for col in ("mid INTEGER", "taken REAL"):          # id del mensaje (para responderle) y cuota realmente tomada
            try:
                self.db.execute(f"ALTER TABLE hbets ADD COLUMN {col}")
            except sqlite3.OperationalError:
                pass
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

    def _send_id(self, text: str):
        chat = self.chat()
        if not (self.token and chat):
            return None
        try:
            return self._send_fn(text, chat)
        except Exception:  # noqa: BLE001 - a Telegram hiccup must not stop the collector
            return None

    def _send(self, text: str) -> bool:
        return self._send_id(text) is not None

    def _send_legacy(self, text: str) -> bool:
        return self._send(text) if self.legacy_send else False

    # -- live path -----------------------------------------------------------------------------
    def observe(self, s: MatchState) -> dict | None:
        """One live-list state. Records the legacy paper tests, then settles the tool candidates queued for this state."""
        try:
            return self._observe_core(s)
        finally:
            self._drain(s)

    def _observe_core(self, s: MatchState) -> dict | None:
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
            if self._send_legacy(self.message(s, pick, also_p=also)):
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
        if not same and self._send_legacy(self.message(s, pp, tag="AZUL-P")):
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
        if self._send_legacy(text):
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
        if self._send_legacy(text):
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

    # -- HERRAMIENTA ÚNICA (ver herramienta.py) ------------------------------------------------------
    def st_bet(self, rule: str, s: MatchState, al) -> None:
        """Hook de SOLO LECTURA: una ST (st0/st3/st5) abrió una apuesta en su libro. Se encola y se resuelve al terminar
        observe() de ese mismo estado (así el modelo ya creó el partido y no se altera nada de producción)."""
        if len(self.pending) < 500:
            self.pending.append((rule, s, al))

    def _drain(self, s: MatchState) -> None:
        if not self.pending:
            return
        mine = [x for x in self.pending if x[1].game_id == s.game_id]
        self.pending = [x for x in self.pending if x[1].game_id != s.game_id]
        for rule, st, al in mine:
            try:
                self._tool_decide(rule, st, al)
            except Exception:  # noqa: BLE001 - capa de prueba
                log.warning("herramienta %s failed", rule, exc_info=True)

    def _score(self, s: MatchState, t: int, line: float) -> tuple[float, dict] | None:
        """Probabilidad azul de 'menos de LINE' en este instante (misma fila que el modelo habría puntuado)."""
        g = self.core.games.get(s.game_id)
        if g is None:
            return None
        k = len(laboratorio.done_sets(list(s.sets)))
        seen = g["seen"]
        if k not in seen:                      # el modelo no miró esta etapa: no se toca su estado
            return None
        seen.remove(k)
        try:
            rows = self.core.snapshot(s.game_id, t, s.live, list(s.sets), ladder_rows(s), s.league or s.league_en, s.home, s.away)
        finally:
            if k not in seen:
                seen.append(k)
        for r in rows:
            if r["side"] == "under" and abs(r["line"] - line) < 1e-9:
                return self.model.prob(r["x"]), r
        return None

    def _psel(self, s: MatchState, t: int, r: dict) -> float | None:
        """Puntaje tipo SELECTA, solo para registrar y comparar jueces; no decide nada."""
        try:
            if s.game_id not in self.sel.games:
                return None
            g, ctx = self.sel.games[s.game_id], self.sel.context(s.game_id, t)
            micro = selecta.vector(r["side"], r["line"], t, *ctx)
            return self.smodel.prob(self.smodel.features(r, 0.5 if g["ph"] is None else g["ph"], g["diff"], micro))
        except Exception:  # noqa: BLE001
            return None

    def _tool_decide(self, rule: str, s: MatchState, al) -> None:
        gid, t = s.game_id, int(s.fetched_ms)
        if self.db.execute("SELECT 1 FROM hbets WHERE game_id=? AND rule=?", (gid, rule)).fetchone():
            return
        inplay = sum(getattr(al, "inplay", None) or (0, 0))
        sc = self._score(s, t, al.line)
        p, row = (sc[0], sc[1]) if sc else (None, None)
        psel = self._psel(s, t, row) if row else None
        prior = [dict(rule=r, prob=pr, mult=m) for r, pr, m in self.db.execute(
            "SELECT rule,prob,mult FROM hbets WHERE game_id=? AND status='ok' ORDER BY id", (gid,))]
        ok, why, nth, mult = herramienta.decide(rule, inplay, p, prior)
        done = laboratorio.done_sets(list(s.sets))
        sets = ";".join(f"{a}-{b}" for a, b in done)
        self.db.execute(
            "INSERT INTO hbets(game_id,ts_ms,rule,players,league,k,sets,inplay,side,line,price,prob,psel,nth,mult,status) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (gid, t, rule, f"{s.home} vs {s.away}", s.league, len(done), sets, inplay, "under", al.line, al.price, p, psel,
             nth, mult if ok else 1.0, why))
        self.db.commit()
        if ok:
            p1 = prior[0]["prob"] if prior else None
            fancy = self.tool_message(s, al, p, nth, mult, len(done), sets, t, rule=rule, psel=psel, p1=p1)
            plain = self.tool_message(s, al, p, nth, mult, len(done), sets, t, rule=rule, psel=psel, p1=p1, fancy=False)
            mid = self._send_id(fancy)
            if mid is None:                                      # si el cliente no admite el bloque plegable, sale la versión simple
                mid = self._send_id(plain)
            if mid is not None:
                self.db.execute("UPDATE hbets SET sent=1, mid=? WHERE game_id=? AND rule=?", (int(mid), gid, rule))
                self.db.commit()

    # -- saldo y stake en dinero (el saldo se guarda ofuscado: el archivo del laboratorio es público) ----------
    def set_balance(self, amount: float, now_ms: int) -> None:
        self._kv("bal0", str(int(round(amount * 100)) ^ self._mask()))
        self._kv("bal_t0", str(int(now_ms)))

    def unit_pct(self) -> float:
        v = self._kv("unit_pct")
        return float(v) if v else 0.3           # por defecto 0,3 % del saldo por cada x1 (ver lab/MEMORIA §29)

    def balance(self) -> float | None:
        v = self._kv("bal0")
        if not v:
            return None
        b = (int(v) ^ self._mask()) / 100.0
        t0 = int(self._kv("bal_t0") or 0)
        pct = self.unit_pct() / 100.0
        for mult, price, res in self.db.execute(
                "SELECT mult,price,result FROM hbets WHERE status='ok' AND ts_ms>=? AND result IN ('W','L') ORDER BY ts_ms", (t0,)):
            stake = mult * pct * b                      # cada apuesta se dimensiona sobre el saldo de ese momento
            b += stake * (price - 1) if res == "W" else -stake
        return b

    def tool_message(self, s: MatchState, al, p: float | None, nth: int, mult: float, k: int, sets: str, t: int, *,
                     rule: str = "", psel: float | None = None, p1: float | None = None, fancy: bool = True) -> str:
        """Tarjeta limpia: arriba solo la apuesta; el detalle técnico (nivel, probabilidades, regla) va plegado abajo."""
        if p is not None:
            name, icon, _ = herramienta.tier_of(p)
            fl = herramienta.floor_price(p)
        else:
            name, icon, fl = "—", "⚪", round(al.price * 0.96, 2)
        bal = self.balance()
        stake = (f"Apuesta <b>{mult * self.unit_pct() / 100 * bal:,.2f}</b>  ({mult:g} u)" if bal is not None
                 else f"Apuesta <b>{mult:g} u</b>")
        done = [x for x in sets.split(";") if x]
        when = ("Antes de empezar" if k == 0 else f"Tras {k} set{'s' if k > 1 else ''} ({', '.join(done)})")
        league = html.escape((s.league or "").replace(". ", " · "))
        rtxt = {"st0": "prepartido", "st3": "tras el 1er set", "st5": "tras el 2º set"}.get(rule, rule)
        det = [f"Nivel {name}" + (f" · probabilidad {p * 100:.0f} %" if p is not None else " · sin puntaje")]
        if psel is not None:
            det.append(f"SELECTA {psel * 100:.0f} %")
        det.append(f"señal {rule.upper()} ({rtxt})")
        if nth == 2:
            det.append("2ª alerta del partido" + (f" (la 1ª tenía {p1 * 100:.0f} %, el puntaje no bajó)" if p1 else ""))
        det.append(f"hora Cuba {_cuba(t)}")
        det.append("responde a este mensaje con la cuota que te pagaron para medir tu ROI real")
        head = f"{icon} <b>UNDER {al.line:g}</b> @ <b>{al.price:.2f}</b>" + ("  ·  refuerzo" if nth == 2 else "")
        body = (f"{head}\n{stake}\n\n<code>{html.escape(s.home)}</code>\n<code>{html.escape(s.away)}</code>\n"
                f"{league}\n{when}\nCuota mínima {fl:.2f} · solo esta línea")
        tail = html.escape(" · ".join(det))
        return body + (f"\n\n<blockquote expandable>{tail}</blockquote>" if fancy else f"\n\n<i>{tail}</i>")

    def tool_summary(self, since_ms: int = 0, until_ms: int = 2**62) -> dict:
        rows = self.db.execute("SELECT result,pnl,mult,status FROM hbets WHERE ts_ms>=? AND ts_ms<?", (since_ms, until_ms)).fetchall()
        ok = [r for r in rows if r[3] == "ok"]
        done = [r for r in ok if r[0] in ("W", "L")]
        won = sum(r[0] == "W" for r in done)
        out = {"alerts": len(ok), "settled": len(done), "won": won, "lost": len(done) - won,
               "staked": round(sum(r[2] for r in done), 2), "units": round(sum(r[1] for r in done), 2), "dropped": {}}
        for r in rows:
            if r[3] != "ok":
                out["dropped"][r[3].replace("fuera: ", "")] = out["dropped"].get(r[3].replace("fuera: ", ""), 0) + 1
        return out

    def settle_candidates(self, game_id: int, total: int) -> None:
        """Mirror an official operation-ledger result into the isolated trial book."""
        rows = self.db.execute(
            "SELECT id,side,line,price,mult FROM hbets WHERE game_id=? AND result IS NULL",
            (game_id,),
        ).fetchall()
        for row_id, side, line, price, mult in rows:
            result = "P" if total == line else (
               "W" if (total < line) == (side == "under") else "L"
            )
            pnl = 0.0 if result == "P" else (
               mult * (price - 1) if result == "W" else -mult
            )
            self.db.execute(
               "UPDATE hbets SET final_total=?,result=?,pnl=? WHERE id=?",
               (total, result, pnl, row_id),
            )
        self.db.commit()

    def void_candidates(self, game_id: int) -> None:
        self.db.execute(
            "UPDATE hbets SET result='V',pnl=0 WHERE game_id=? AND result IS NULL",
            (game_id,),
        )
        self.db.commit()

    def tool_report(self, title: str, m: dict) -> str:
        hit = f"{100 * m['won'] / m['settled']:.0f} %" if m["settled"] else "-"
        roi = f"{100 * m['units'] / m['staked']:+.1f} %" if m["staked"] else "-"
        drop = " · ".join(f"{k} {v}" for k, v in m["dropped"].items()) or "ninguna"
        bal = self.balance()
        sal = f"\nSaldo <b>{bal:,.2f}</b>" if bal is not None else ""
        real = self.real_price_line()
        return (f"<b>RESUMEN · {title}</b>\nAlertas {m['alerts']} · liquidadas {m['settled']} · acierto {hit}\n"
                f"Resultado <b>{m['units']:+.2f} u</b> · ROI {roi}{sal}{real}\n<i>Descartadas: {drop}</i>")

    @staticmethod
    def _tool_book_stats(rows: list[dict]) -> dict:
        settled = sorted(
            (row for row in rows if row["result"] in ("W", "L")),
            key=lambda row: (row["ts_ms"], row["id"]),
        )
        n = len(settled)
        wins = sum(row["result"] == "W" for row in settled)
        units = sum(
            row["price"] - 1 if row["result"] == "W" else -1
            for row in settled
        )
        weighted_units = sum(
            (row["price"] - 1 if row["result"] == "W" else -1) * row["mult"]
            for row in settled
        )
        weighted_stake = sum(row["mult"] for row in settled)
        taken_rows = [row for row in settled if row["taken"] is not None]
        taken_units = sum(
            (row["taken"] - 1 if row["result"] == "W" else -1) * row["mult"]
            for row in taken_rows
        )
        taken_stake = sum(row["mult"] for row in taken_rows)
        equity = peak = max_drawdown = 0.0
        losing_streak = max_losing_streak = 0
        for row in settled:
            pnl = row["price"] - 1 if row["result"] == "W" else -1
            equity += pnl
            peak = max(peak, equity)
            max_drawdown = max(max_drawdown, peak - equity)
            if row["result"] == "L":
                losing_streak += 1
                max_losing_streak = max(max_losing_streak, losing_streak)
            else:
                losing_streak = 0
        unique = []
        seen_games = set()
        for row in settled:
            if row["game_id"] not in seen_games:
                unique.append(row)
                seen_games.add(row["game_id"])
        unique_equity = unique_peak = unique_drawdown = 0.0
        unique_streak = unique_max_streak = 0
        for row in unique:
            pnl = row["price"] - 1 if row["result"] == "W" else -1
            unique_equity += pnl
            unique_peak = max(unique_peak, unique_equity)
            unique_drawdown = max(unique_drawdown, unique_peak - unique_equity)
            if row["result"] == "L":
                unique_streak += 1
                unique_max_streak = max(unique_max_streak, unique_streak)
            else:
                unique_streak = 0
        return {
            "alerts": len(rows),
            "settled": n,
            "wins": wins,
            "losses": n - wins,
            "pushes": sum(row["result"] == "P" for row in rows),
            "voids": sum(row["result"] == "V" for row in rows),
            "open": sum(row["result"] is None for row in rows),
            "sent": sum(row["sent"] == 1 for row in rows),
            "hit": wins / n if n else None,
            "units": units,
            "roi": units / n if n else None,
            "weighted_units": weighted_units,
            "weighted_stake": weighted_stake,
            "weighted_roi": weighted_units / weighted_stake if weighted_stake else None,
            "taken_count": len(taken_rows),
            "taken_roi": taken_units / taken_stake if taken_stake else None,
            "max_drawdown": max_drawdown,
            "max_losing_streak": max_losing_streak,
            "unique": len(unique),
            "unique_wins": sum(row["result"] == "W" for row in unique),
            "unique_units": sum(
                row["price"] - 1 if row["result"] == "W" else -1
                for row in unique
            ),
            "unique_max_drawdown": unique_drawdown,
            "unique_max_losing_streak": unique_max_streak,
        }

    def tool_recent_report(self, now_ms: int, days: int = 7) -> str:
        """Compare accepted trial alerts with all captured ST candidates over closed Cuba days."""
        day_index = (now_ms - DAY_SHIFT_MS) // 86_400_000
        end_ms = day_index * 86_400_000 + DAY_SHIFT_MS
        start_ms = end_ms - days * 86_400_000
        rows = [
            dict(zip(
                ("id", "game_id", "ts_ms", "price", "mult", "status", "sent", "result", "taken"),
                row,
            ))
            for row in self.db.execute(
                "SELECT id,game_id,ts_ms,price,mult,status,sent,result,taken FROM hbets "
                "WHERE ts_ms>=? AND ts_ms<? ORDER BY ts_ms,id",
                (start_ms, end_ms),
            )
        ]
        if not rows:
            return "<b>PRUEBA vs operación</b>\nTodavía no hay alertas en días cerrados."

        selected = [row for row in rows if row["status"] == "ok"]
        trial = self._tool_book_stats(selected)
        baseline = self._tool_book_stats(rows)
        first_day = time.strftime(
            "%d/%m", time.gmtime((start_ms - DAY_SHIFT_MS) / 1000)
        )
        last_day = time.strftime(
            "%d/%m", time.gmtime((end_ms - 1 - DAY_SHIFT_MS) / 1000)
        )

        def percent(value: float | None) -> str:
            return "—" if value is None else f"{100 * value:+.1f}%"

        def hit(value: float | None) -> str:
            return "—" if value is None else f"{100 * value:.1f}%"

        def book_line(label: str, stats: dict) -> str:
            return (
                f"{label}: <b>{stats['settled']:,}</b> liquidadas · "
                f"{hit(stats['hit'])} acierto · ROI {percent(stats['roi'])} · "
                f"{stats['units']:+.1f} u (1u plana)"
            )

        out = [
            f"<b>PRUEBA vs operación</b> · {days} días Cuba cerrados ({first_day}–{last_day})",
            "Cuota anunciada; abiertas y anuladas excluidas; ROI por 1u plana.",
            book_line("Herramienta", trial),
            book_line("Candidatas ST capturadas", baseline),
            (
                f"Partidos únicos: herramienta {trial['unique']:,}, "
                f"{hit(trial['unique_wins'] / trial['unique'] if trial['unique'] else None)} "
                f"acierto, ROI {percent(trial['unique_units'] / trial['unique'] if trial['unique'] else None)}, "
                f"caída {trial['unique_max_drawdown']:.1f} u, racha {trial['unique_max_losing_streak']}; "
                f"base {baseline['unique']:,}, "
                f"{hit(baseline['unique_wins'] / baseline['unique'] if baseline['unique'] else None)}, "
                f"ROI {percent(baseline['unique_units'] / baseline['unique'] if baseline['unique'] else None)}, "
                f"caída {baseline['unique_max_drawdown']:.1f} u, racha {baseline['unique_max_losing_streak']}."
            ),
            (
                f"Selección {100 * trial['alerts'] / baseline['alerts']:.0f}% de alertas · "
                f"enviadas {trial['sent']}/{trial['alerts']} · "
                f"por alerta: caída máx. {trial['max_drawdown']:.1f} vs {baseline['max_drawdown']:.1f} u, "
                f"racha perdedora {trial['max_losing_streak']} vs {baseline['max_losing_streak']}."
            ),
            (
                f"Abiertas: {trial['open']} herramienta / {baseline['open']} base · "
                f"anuladas: {trial['voids']} / {baseline['voids']}."
            ),
            (
                f"Con stake por nivel simulado: ROI {percent(trial['weighted_roi'])}, "
                f"{trial['weighted_units']:+.1f} u sobre {trial['weighted_stake']:.0f} u."
            ),
            "<b>Día por día</b> · aciertos y ROI; prueba / base ST:",
        ]
        for offset in range(days):
            day_start = start_ms + offset * 86_400_000
            day_end = day_start + 86_400_000
            day_rows = [row for row in rows if day_start <= row["ts_ms"] < day_end]
            day_selected = [row for row in day_rows if row["status"] == "ok"]
            a = self._tool_book_stats(day_selected)
            b = self._tool_book_stats(day_rows)
            day = time.strftime(
                "%d/%m", time.gmtime((day_start - DAY_SHIFT_MS) / 1000)
            )
            out.append(
                f"{day} · {a['wins']}/{a['settled']} {hit(a['hit'])} {percent(a['roi'])} / "
                f"{b['wins']}/{b['settled']} {hit(b['hit'])} {percent(b['roi'])}"
            )
        out.append(
            "<i>Comparación descriptiva, no prueba estadística; las alertas de un partido "
            "se parecen entre sí. Caída y racha siguen el orden de alerta; no es dinero real.</i>"
        )
        if trial["taken_count"]:
            out.append(
                f"Cuota realmente anotada: {trial['taken_count']} apuestas · "
                f"ROI {percent(trial['taken_roi'])}."
            )
        else:
            out.append("Sin cuotas realmente pagadas anotadas en este período.")
        return "\n".join(out)

    def real_price_line(self) -> str:
        rows = self.db.execute("SELECT mult,price,taken,result FROM hbets WHERE status='ok' AND taken IS NOT NULL AND result IN ('W','L')").fetchall()
        if not rows:
            return ""
        st = sum(r[0] for r in rows)
        alert = sum(r[0] * (r[1] - 1) if r[3] == "W" else -r[0] for r in rows)
        real = sum(r[0] * (r[2] - 1) if r[3] == "W" else -r[0] for r in rows)
        slip = sum(r[2] - r[1] for r in rows) / len(rows)
        return (f"\nTu cuota real ({len(rows)} apuestas): ROI {100 * real / st:+.1f} % (con la cuota de la alerta {100 * alert / st:+.1f} %) · "
                f"diferencia media {slip:+.2f}")

    def tool_tiers(self) -> str:
        rows = self.db.execute("SELECT prob,result,pnl FROM hbets WHERE status='ok' AND result IN ('W','L')").fetchall()
        out = ["Nivel  Alert  Acierto  Unidades"]
        for lo, name, icon, _ in herramienta.TIERS:
            hi = next((t[0] for t in reversed(herramienta.TIERS) if t[0] > lo), 9.0)
            x = [r for r in rows if r[0] is not None and lo <= r[0] < hi]
            if x:
                out.append(f"{name:<5}  {len(x):>5}  {100 * sum(r[1] == 'W' for r in x) / len(x):>6.0f}%  {sum(r[2] for r in x):>+8.1f}")
        n = [r for r in rows if r[0] is None]
        if n:
            out.append(f"{'s/p':<5}  {len(n):>5}  {100 * sum(r[1] == 'W' for r in n) / len(n):>6.0f}%  {sum(r[2] for r in n):>+8.1f}")
        return "<b>Por nivel</b>\n<pre>" + "\n".join(out) + "</pre>" if len(out) > 1 else ""

    def tool_laguna(self) -> str:
        rows = self.db.execute("SELECT ts_ms,pnl FROM hbets WHERE status='ok' AND result IN ('W','L') ORDER BY ts_ms").fetchall()
        if not rows:
            return ""
        eq = peak = 0.0
        tpeak = rows[0][0]
        for ts, pnl in rows:
            eq += pnl
            if eq >= peak:
                peak, tpeak = eq, ts
        dd, h = peak - eq, (rows[-1][0] - tpeak) / 3600000
        return "Estás en máximo histórico." if dd < 1e-9 else f"Laguna actual: {dd:.1f} u bajo el máximo, hace {h:.1f} h."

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
        for rid, side, line, price, mult in self.db.execute(
                "SELECT id,side,line,price,mult FROM hbets WHERE game_id=? AND result IS NULL", (game_id,)).fetchall():
            result = "P" if total == line else ("W" if total < line else "L")
            pnl = 0.0 if result == "P" else (mult * (price - 1) if result == "W" else -mult)
            self.db.execute("UPDATE hbets SET final_total=?, result=?, pnl=? WHERE id=?", (total, result, pnl, rid))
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
                h = self.tool_summary(start, start + 86_400_000)
                if h["alerts"]:
                    self._send(self.tool_report("resumen del día", h))
                    self._send(self.tool_laguna())
                m = self.summary(start, start + 86_400_000)
                if m["alerts"]:
                    self._send_legacy(self.report("resumen del día", m))
                j = self.summary(start, start + 86_400_000, "jbets")
                if j["alerts"]:
                    self._send_legacy(self.report("PRUEBA JUGADOR, resumen del día", j))
                x = self.summary(start, start + 86_400_000, "sbets")
                if x["alerts"]:
                    self._send_legacy(self.report("⭐ SELECTA, resumen del día", x))
                pq = self.summary(start, start + 86_400_000, "pbets")
                if pq["alerts"]:
                    self._send_legacy(self.report("🔷 AZUL-P, resumen del día", pq))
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
                self._send("<b>LAB activado.</b> Este canal es solo tuyo. Escribe /resumen para ver cómo va la herramienta.")
            elif text.startswith("/resumen") and chat == self.chat():
                self._send(self.tool_report("desde el inicio", self.tool_summary()))
                self._send(self.tool_recent_report(int(time.time() * 1000)))
                tt = self.tool_tiers()
                if tt:
                    self._send(tt)
                lg = self.tool_laguna()
                if lg:
                    self._send(lg)
            elif (msg.get("reply_to_message") or {}).get("message_id") and chat == self.chat() and not text.startswith("/"):
                try:
                    val = float(text.replace(",", ".").replace("cuota", "").replace("@", "").strip())
                    if not 1.01 <= val <= 10:
                        raise ValueError
                except ValueError:
                    self._send("Responde a la alerta solo con la cuota que te pagaron, por ejemplo: <code>2.06</code>")
                    continue
                row = self.db.execute("SELECT id,price FROM hbets WHERE mid=?", (int(msg["reply_to_message"]["message_id"]),)).fetchone()
                if row is None:
                    self._send("No encuentro esa alerta. Responde directamente a un mensaje de alerta.")
                else:
                    self.db.execute("UPDATE hbets SET taken=? WHERE id=?", (val, row[0]))
                    self.db.commit()
                    self._send(f"Anotado: te pagaron <b>{val:.2f}</b> (la alerta decía {row[1]:.2f}, diferencia {val - row[1]:+.2f}).")
            elif text.startswith("/saldo") and chat == self.chat():
                arg = text.split(maxsplit=1)[1].replace(",", ".").strip() if len(text.split(maxsplit=1)) > 1 else ""
                try:
                    if arg:
                        self.set_balance(float(arg), int(time.time() * 1000))
                except ValueError:
                    self._send("Escribe el saldo como número, por ejemplo: <code>/saldo 500</code>")
                    continue
                bal = self.balance()
                if bal is None:
                    self._send("Aún no has puesto tu saldo. Escribe <code>/saldo 500</code> (o tu cantidad).")
                else:
                    self._send(f"Saldo <b>{bal:,.2f}</b> · 1 unidad = {self.unit_pct():g} % = <b>{bal * self.unit_pct() / 100:,.2f}</b>\n"
                               "Cambia la unidad con <code>/unidad 1</code> (porcentaje del saldo por cada x1).")
            elif text.startswith("/unidad") and chat == self.chat():
                try:
                    v = float(text.split(maxsplit=1)[1].replace(",", ".").strip())
                    if not 0.05 <= v <= 10:
                        raise ValueError
                    self._kv("unit_pct", str(v))
                    self._send(f"Unidad fijada en {v:g} % del saldo.")
                except (ValueError, IndexError):
                    self._send("Escribe un porcentaje entre 0,05 y 10, por ejemplo: <code>/unidad 1</code>")
            elif text.startswith("/observacion") and chat == self.chat():
                self._send(self.report("azul (papel), desde el inicio", self.summary()))
                self._send(self.report("PRUEBA JUGADOR (papel)", self.summary(table="jbets")))
                self._send(self.report("🔷 AZUL-P (papel)", self.summary(table="pbets")))
                self._send(self.report("⭐ SELECTA (papel)", self.summary(table="sbets")))
