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
from vectiq.signals import laboratorio

SEED = Path(__file__).with_name("laboratorio_seed.json")
DAY_SHIFT_MS = 11 * 3600_000          # betting day starts 6 AM Cuba = 11:00 UTC
POLL_S = 30.0
STALE_MS = 24 * 3600_000

SCHEMA = """
CREATE TABLE IF NOT EXISTS bets(
  game_id INTEGER PRIMARY KEY, ts_ms INTEGER, players TEXT, league TEXT, k INTEGER, sets TEXT, side TEXT, line REAL,
  price REAL, prob REAL, ev REAL, model TEXT, sent INTEGER DEFAULT 0, final_total INTEGER, result TEXT, pnl REAL);
CREATE TABLE IF NOT EXISTS players(name TEXT PRIMARY KEY, w REAL, s REAL, t INTEGER);
CREATE TABLE IF NOT EXISTS games(game_id INTEGER PRIMARY KEY, ts_ms INTEGER, state TEXT);
CREATE TABLE IF NOT EXISTS kv(k TEXT PRIMARY KEY, v TEXT);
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
                 model: laboratorio.Model | None = None, send=None, updates=None) -> None:
        self.path = Path(path)
        self.token = token if token is not None else os.environ.get("VECTIQ_LAB_TOKEN") or None
        self.env_chat = chat_id if chat_id is not None else os.environ.get("VECTIQ_LAB_CHAT") or None
        self.model = model or laboratorio.Model.load()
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
        rows = self.core.snapshot(s.game_id, t, s.live, list(s.sets), ladder_rows(s), s.league or s.league_en, s.home, s.away)
        g = self.core.games.get(s.game_id)
        if not rows:
            return None
        self.db.execute("INSERT OR REPLACE INTO games VALUES(?,?,?)", (s.game_id, t, json.dumps(g, ensure_ascii=False)))
        pick = self.model.pick(rows)
        if pick is None or self.db.execute("SELECT 1 FROM bets WHERE game_id=?", (s.game_id,)).fetchone():
            self.db.commit()
            return None
        self.db.execute("INSERT INTO bets(game_id,ts_ms,players,league,k,sets,side,line,price,prob,ev,model) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                        (s.game_id, t, f"{s.home} vs {s.away}", s.league, pick["k"], pick["sets"], pick["side"],
                         pick["line"], pick["price"], pick["p"], pick["ev"], self.model.version))
        self.db.commit()
        if self._send(self.message(s, pick)):
            self.db.execute("UPDATE bets SET sent=1 WHERE game_id=?", (s.game_id,))
            self.db.commit()
        return pick

    def message(self, s: MatchState, p: dict) -> str:
        side = "MENOS DE" if p["side"] == "under" else "MÁS DE"
        when = "antes de empezar" if p["k"] == 0 else f"tras {p['k']} set(s): {p['sets'].replace(';', ' · ')}"
        floor = math.ceil((1 + self.model.threshold) / p["p"] * 100) / 100
        return (f"<b>LAB · {side} {p['line']:g} puntos @ {p['price']:.2f}</b>\n"
                f"{html.escape(s.home)} vs {html.escape(s.away)}\n{html.escape(s.league or '')} · {when}\n"
                f"Acierto estimado {p['p'] * 100:.0f} % · no tomar por debajo de {floor:.2f} ni con otra línea\n"
                f"Hora Cuba {_cuba(p['t'])}")

    def final(self, game_id: int, total: int) -> None:
        now = int(time.time() * 1000)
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
        self.db.commit()

    # -- commands and daily report -------------------------------------------------------------
    def summary(self, since_ms: int = 0, until_ms: int = 2**62) -> dict:
        rows = self.db.execute("SELECT result,pnl FROM bets WHERE ts_ms>=? AND ts_ms<?", (since_ms, until_ms)).fetchall()
        done = [r for r in rows if r[0] in ("W", "L")]
        won = sum(r[0] == "W" for r in done)
        return {"alerts": len(rows), "settled": len(done), "won": won, "lost": len(done) - won,
                "units": round(sum(r[1] for r in done), 2)}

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
            for gid, ts in self.db.execute("SELECT game_id,ts_ms FROM games").fetchall():
                if now_ms - ts > STALE_MS:
                    self.core.games.pop(gid, None)
                    self.db.execute("DELETE FROM games WHERE game_id=?", (gid,))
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
