"""Wide raw capture: every sport Betwinner lists, losslessly, in short runs (no signals, no Telegram, no trading).

Purpose: look for edges outside table tennis *from the raw JSON* (same endpoints and tape format as the TT collector),
keep what shows an edge and drop the rest. Nothing is filtered at capture time: a sport is only skipped when the
board has no match for it.

Per cycle: ``Get1x2_VZip?sports=<id>`` for every *active* sport (one with matches at the last discovery pass),
plus a bounded number of ``GetGameZip`` calls (full ladders, per-period sub-games, live stats) rotated over the
live matches, least-recently-fetched first. Pre-match boards (``LineFeed``) are read every few minutes.
Records go to the usual hourly zstd tape; ``kind`` is ``item`` / ``game`` / ``line`` and each item carries ``_sp`` (sport id).
"""
from __future__ import annotations

import json
import logging
import shutil
import time
from collections import defaultdict
from pathlib import Path
from typing import Any, Callable

from vectiq.feed.client import BetwinnerClient, CircuitOpen
from vectiq.store.tape import TapeWriter

log = logging.getLogger("vectiq.wide")

# Sport ids seen in the site's own menu (NETMAP capture of 6 Dec 2026). Unknown ids are harmless: they return no matches.
SPORT_IDS: dict[int, str] = {
    1: "Football", 2: "Ice Hockey", 3: "Basketball", 4: "Tennis", 6: "Volleyball", 7: "Rugby", 8: "Handball",
    10: "Table Tennis", 16: "Badminton", 19: "Biathlon", 23: "Ski Jumping", 26: "Formula 1", 29: "Beach Volleyball",
    30: "Snooker", 40: "Esports", 41: "Golf", 44: "Horse Racing", 57: "Athletics", 66: "Cricket", 67: "Floorball",
    68: "Greyhound Racing", 80: "Gaelic Football", 82: "Lottery", 85: "FIFA", 86: "Counter Strike",
    89: "Esports Ice Hockey", 90: "Esports UFC", 91: "Esports Basketball", 92: "Trotting", 94: "Esports Tennis",
    96: "World of tanks", 97: "Dota", 99: "Esports Cricket", 100: "Esports Handball", 101: "Esports Wrestling",
    103: "Mortal Kombat", 109: "Rocket League", 114: "Esports Rugby", 115: "Esports American Football",
    116: "Esports Rally", 117: "Need for Speed", 120: "Esports Golf", 125: "Call Of Duty", 128: "StreetFighter",
    129: "Esports F1", 130: "Esports Lacrosse", 136: "Angry Birds", 139: "Esports Floorball", 141: "King of Fighters",
    143: "Injustice", 144: "PES", 145: "Tekken", 146: "TwentyOne", 150: "StarCraft 2", 153: "Durak", 154: "Flatout",
    160: "Esports Pool", 166: "LaserLeague", 167: "Cyber Poker", 169: "Mutant League", 172: "CrossOut",
    179: "Pixel Cup Soccer", 181: "Killer Instinct", 183: "Table Football Pro", 188: "TvBet",
    190: "Esports Australian Rules", 192: "Blade and Soul", 193: "Assault Squad", 194: "Cut The Rope",
    195: "Subway Surfers", 196: "Sonic", 198: "Lotto", 199: "Crash", 200: "Esports Volleyball", 208: "Overcooked",
    210: "Card Football", 211: "Marble Football", 213: "Sekiro", 218: "Dead Or Alive", 219: "TABS",
    221: "Rumble Stars", 228: "Boxing Champs", 232: "Marble Golf", 233: "Marble Shooting", 236: "Baccarat",
    238: "Mega Baseball", 240: "Marble Fidget Spinners", 241: "Raid: Shadow Legends", 243: "Battleships",
    244: "Marble Billiards", 245: "Marble Collision", 246: "Marble Slides", 247: "Marble Round Target",
    248: "Marble Waves", 250: "Marble Curling", 253: "Marble Race", 254: "Marble LOTTO", 255: "Marble MMA",
    257: "Seka", 258: "Victory Formula", 260: "Marble Block Breaker", 261: "Marble Baseball",
    263: "Street Power Football", 264: "Esports Horse Racing", 265: "Marble Volleyball", 266: "Marble Basketball",
    268: "Russian Lotto", 269: "Winter Olympics", 272: "Esports Bowling", 273: "WWE Battlegrounds",
    274: "Killer Joker", 276: "SEGA Football", 277: "Guilty Gear", 280: "Big Rumble Boxing", 282: "Padel",
    284: "Sette e mezzo", 287: "Crystal", 291: "GigaBash", 292: "Higher vs Lower", 298: "Overwatch", 301: "Roulette",
    302: "Roller Champions", 304: "Power of Power", 305: "Undisputed", 306: "Gold Rush", 310: "World of Warcraft",
    311: "Card Cricket", 316: "Basketball 3x3", 317: "Esports Quidditch", 323: "DeadByDaylight",
    327: "Esports Ski Jumping",
}

# Not captured: table tennis (the TT collector already records it) and pure RNG / casino 'sports' (cards, roulette, lotteries):
# their price is the exact house edge by construction, there is nothing to find and they cost calls and tape space.
# 15/12: también fuera los generadores de azar sin humanos (la casa los precia con su propia fórmula; 767 pruebas sin ventaja, ver lab/WIDE_MEMORIA.md):
# cricket de cartas 311, carreras 116/264, atletismo virtual 57, WWE 101, supervivientes 241, batalla naval 243, Sonic 196, pedidos 208,
# Random Battle/Middle Ages 219, Animal stars 221, Batallas accidentales 96, Random match 166/183, fútbol de cartas 210.
EXCLUDED: frozenset[int] = frozenset({10, 82, 198, 268, 254, 146, 153, 167, 188, 236, 257, 258, 284, 287, 274, 301, 292, 199, 306, 304,
                                      311, 116, 264, 57, 101, 241, 243, 196, 208, 219, 221, 96, 166, 183, 210})

# PAR mode (set-total parity, group 22 / T183 "total of the set is EVEN"): point-set sports where the house prices EVEN at ~2.3-2.5 while
# the real frequency is 58-64 % (see docs/PLAN_04_12.md, "Paridad por set"). Only these sports/leagues get the pre-match detail fetch.
# Research capture of the full pre-match detail (GetGameZip) of the high-volume virtual sports (13/12): no alert of any kind is sent
# from here (PAR_ALERT is empty: the parity mapping was retracted, see docs/PLAN_04_12.md). Sample sizes per market need thousands.
PAR_SPORTS: dict[int, str] = {10: "Table Tennis", 16: "Badminton", 6: "Volleyball", 91: "Esports Basketball", 115: "Esports American Football",
                              85: "FIFA", 89: "Esports Ice Hockey", 144: "PES", 103: "Mortal Kombat", 101: "Esports Wrestling",
                              145: "Best5Fight", 143: "Injustice", 128: "StreetFighter", 116: "Esports Rally", 94: "Esports Tennis",
                              200: "Esports Volleyball", 219: "Random Battle", 130: "Esports Lacrosse", 86: "Wingman", 109: "Rocket League"}


PAR_ALERT: frozenset[int] = frozenset()


def par_ok(sport: int, league: str) -> bool:
    lg = (league or "").lower()
    if sport in (10, 85, 89, 144, 103, 101, 145, 143, 128, 116, 94, 200, 219, 130, 86, 109):
        return True
    if sport == 16:
        if lg.startswith("cb 26"):                                   # virtual Champions League: men only (women has no results service)
            return "women" not in lg and "mujeres" not in lg
        return bool(lg)                                              # real BWF tournaments: capture too (house may price real players worse)
    if sport == 115:
        return "cyber" in lg
    if sport == 6:
        return "vca" in lg or "cbv" in lg
    if sport == 91:
        return "3x3" in lg or "1x1" in lg
    return False


# REAL mode (18/12): human sports with real calendars. Not a virtual-game capture: for each upcoming match the FULL ladder
# (winner, handicap, totals, alternative lines) is fetched at several fixed distances to kick-off, so the opening price, the
# mid price and the closing price of the same market can be compared (price movement, internal consistency, ShootingBets-style value).
REAL_SPORTS: dict[int, str] = {1: "Football", 2: "Ice Hockey", 3: "Basketball", 4: "Tennis", 6: "Volleyball", 8: "Handball",
                               7: "Rugby", 29: "Beach Volleyball", 67: "Floorball", 66: "Cricket"}
REAL_OFFSETS_MIN: tuple[float, ...] = (12.0, 120.0, 480.0)

LADDER_GROUPS = (17, 2, 15, 62)   # totals, handicap, individual totals (same codes as in the TT tape)


def _groups(item: dict[str, Any]) -> set[int]:
    gs = {e.get("G") for e in item.get("E") or []}
    for blk in item.get("AE") or []:
        gs.add(blk.get("G"))
        gs.update(e.get("G") for e in blk.get("ME") or [])
    return {g for g in gs if isinstance(g, int)}


class WideCapture:
    def __init__(self, client: BetwinnerClient, out: Path, *, sports: dict[int, str] | None = None,
                 game_budget: int = 12, rediscover_s: float = 600.0, line_every_s: float = 300.0,
                 absent_polls: int = 3, rotate_every_s: float = 1200.0, results_budget: int = 4, line_count: int = 1500,
                 on_chunk: Callable[[Path], None] | None = None, prematch_s: float = 0.0, max_prematch: int = 40,
                 on_par: Callable[[int, dict[str, Any], int, list[dict[str, Any]], float], None] | None = None,
                 pre_offsets: tuple[float, ...] = (), max_sched: int = 30,
                 clock: Callable[[], float] = time.time) -> None:
        self.c = client
        self.sports = {k: v for k, v in dict(sports or SPORT_IDS).items() if sports is not None or k not in EXCLUDED}
        self.out = Path(out)
        self.chunk_n = 0
        self.tape = TapeWriter(self._chunk_dir() / "tape", flush_every=2000)
        self.absent_polls, self.rotate_every_s, self.on_chunk = absent_polls, rotate_every_s, on_chunk
        self._rot_at = clock() + rotate_every_s
        self.items: dict[int, tuple[int, dict[str, Any]]] = {}     # game_id -> (fetched_ms, last item seen)
        self.miss: dict[int, int] = {}
        self._seen: set[int] = set()
        self._ok_sports: set[int] = set()
        self._ms = 0
        self.results_budget = results_budget
        self.line_count = line_count
        self.line_mix: dict[int, dict[str, int]] = {}   # sport -> {'main': n, 'sub': n} items seen on the pre-match board
        self.res_due: dict[tuple[int, int], list[float]] = {}   # (league id, day start) -> unix times at which to ask the results service
        self.game_budget, self.rediscover_s, self.line_every_s = game_budget, rediscover_s, line_every_s
        self.prematch_s, self.max_prematch, self.on_par = prematch_s, max_prematch, on_par
        self._par_done: set[int] = set()
        self.pre_offsets = tuple(sorted(pre_offsets))              # minutes before kick-off at which each upcoming match's full ladder is fetched
        self.max_sched = max_sched
        self.board: dict[int, tuple[float, int]] = {}              # game_id -> (kick-off unix s, sport) from the pre-match board
        self._sched_done: dict[int, set[float]] = {}
        self.now = clock
        self.active: set[int] = set()
        self._disc_at = -1e18
        self._line_at: dict[int, float] = {}
        self._last_game: dict[int, float] = {}
        self.live: dict[int, int] = {}                       # game_id -> sport (matches seen in the last poll)
        self.stat: dict[int, dict[str, Any]] = defaultdict(lambda: {
            "calls": 0, "fail": 0, "bytes": 0, "games": set(), "live_games": set(), "leagues": set(),
            "with_groups": {g: set() for g in LADDER_GROUPS}, "game_calls": 0, "line_games": set()})

    # -- helpers -----------------------------------------------------------
    def _chunk_dir(self) -> Path:
        return self.out / f"chunk_{int(time.time())}_{self.chunk_n:04d}"

    def _list(self, sport: int, line: bool = False) -> list[dict[str, Any]]:
        if line:
            r = self.c.line_list(sport, self.line_count)
            if not (r.ok and r.payload) and self.line_count != 400:
                r = self.c.line_list(sport, 400)               # the big count was refused: fall back
        else:
            r = self.c.live_list(sport, 250)
        st = self.stat[sport]
        st["calls"] += 1
        st["bytes"] += r.size
        if not r.ok or not r.payload:
            st["fail"] += 1
            return []
        self._ms = r.fetched_ms
        if not line:
            self._ok_sports.add(sport)
        items = r.payload.get("Value") or []
        for it in items:
            gid = int(it["I"])
            it["_sp"] = sport
            self.tape.append("line" if line else "item", gid, it, r.fetched_ms)
            if line:
                if self.pre_offsets and isinstance(it.get("S"), (int, float)):
                    self.board[gid] = (float(it["S"]), sport)
                st["line_games"].add(gid)
                mix = self.line_mix.setdefault(sport, {"main": 0, "sub": 0})
                mix["sub" if it.get("TN") else "main"] += 1
                continue
            self._seen.add(gid)
            self.items[gid] = (r.fetched_ms, it)
            st["games"].add(gid)
            st["leagues"].add(str(it.get("LE") or it.get("L") or ""))
            sc = it.get("SC") or {}
            sls = str(sc.get("SLS", "")).lower()
            if sc.get("FS") is not None or "curso" in sls or "progress" in sls or sc.get("PS"):
                st["live_games"].add(gid)
            for g in _groups(it) & set(LADDER_GROUPS):
                st["with_groups"][g].add(gid)
            self.live[gid] = sport
        return items

    def _sweep(self) -> None:
        """A match absent from a successful list for `absent_polls` polls is over: write a `gone` record with its last state.

        Without this the tape cannot tell a finished match from one that is still running but unchanged (records are
        written only on change), and totals would be settled against partial scores."""
        for gid in list(self.items):
            ms, it = self.items[gid]
            if it.get("_sp") not in self._ok_sports:
                continue
            if gid in self._seen:
                self.miss.pop(gid, None)
                continue
            self.miss[gid] = self.miss.get(gid, 0) + 1
            if self.miss[gid] >= self.absent_polls:
                sc = it.get("SC") or {}
                li, st = it.get("LI"), it.get("S")
                if isinstance(li, int) and isinstance(st, int):
                    d0 = st - st % 86400
                    self.res_due.setdefault((li, d0), [self.now() + 240, self.now() + 2400])
                self.tape.append("gone", gid, {"_sp": it.get("_sp"), "SI": it.get("SI"), "LE": it.get("LE"), "L": it.get("L"), "LI": li,
                                               "last_ms": ms, "SC": sc, "S": it.get("S")}, self._ms or ms)
                del self.items[gid]
                self.miss.pop(gid, None)
        self._seen.clear()
        self._ok_sports.clear()

    def _results(self) -> None:
        """Authoritative finals: ask the results service for leagues whose matches just ended (at +4 min and +40 min).

        Written as `result` records so the tape-derived final scores can be verified against the house's own settlement."""
        n = 0
        for key in sorted(self.res_due, key=lambda k: self.res_due[k][0]):
            due = self.res_due[key]
            if not due or due[0] > self.now() or n >= self.results_budget:
                continue
            n += 1
            due.pop(0)
            li, d0 = key
            r = self.c.results(li, d0, d0 + 86400)
            if r.ok and r.payload:
                self.tape.append("result", li, {"LI": li, "day": d0, "payload": r.payload}, r.fetched_ms)
            if not due:
                del self.res_due[key]

    def rotate(self, final: bool = False) -> None:
        """Close the current chunk (own folder) so it can be published, and start a new one."""
        self.tape.flush()
        done = self.tape.root.parent
        if final:
            self.write_summary(done)
        if self.on_chunk is not None:
            try:
                self.on_chunk(done)
            except Exception:
                log.exception("publish failed (chunk kept for the next attempt)")
        if not final:
            self.chunk_n += 1
            self.tape.root = self._chunk_dir() / "tape"
            self._rot_at = self.now() + self.rotate_every_s

    def discover(self) -> None:
        found = set()
        for sp in sorted(self.sports):
            try:
                items = self._list(sp)
            except CircuitOpen:
                break
            if items:
                found.add(sp)
        self.active = found
        self._disc_at = self.now()
        self._sweep()
        log.info("discovery: %d sports with matches: %s", len(found), sorted(found))

    # -- one cycle ---------------------------------------------------------
    def step(self) -> int:
        t = self.now()
        if t - self._disc_at >= self.rediscover_s or not self.active:
            self.discover()
            return len(self.live)
        self.live.clear()
        n = 0
        for sp in sorted(self.active):
            n += len(self._list(sp))
        self._sweep()
        self._results()
        if self.pre_offsets:
            self._sched_fetch()
        if self.prematch_s > 0:
            self._par_fetch()
            return n
        # pre-match board, staggered
        for sp in sorted(self.active):
            if t - self._line_at.get(sp, -1e18) >= self.line_every_s:
                self._line_at[sp] = t
                self._list(sp, line=True)
        # full ladders for the matches fetched longest ago
        order = sorted(self.live, key=lambda g: self._last_game.get(g, 0.0))[: self.game_budget]
        for gid in order:
            r = self.c.game(gid)
            self._last_game[gid] = t
            st = self.stat[self.live[gid]]
            st["game_calls"] += 1
            if r.ok and r.payload and r.payload.get("Value"):
                v = r.payload["Value"]
                v["_sp"] = self.live[gid]
                self.tape.append("game", gid, v, r.fetched_ms)
                for g in {ge.get("G") for ge in v.get("GE") or []} & set(LADDER_GROUPS):
                    st["with_groups"][g].add(gid)
        return n

    def _sched_fetch(self) -> None:
        """REAL mode: fetch the full ladder of each upcoming match once per distance-to-kick-off in `pre_offsets` (soonest kick-offs first).

        A match first seen late (already inside a window) takes only the smallest window it is in; the larger ones are marked done."""
        now_s = (self._ms / 1000.0) if self._ms else self.now()
        due = []
        for gid, (start, sp) in list(self.board.items()):
            dt = (start - now_s) / 60.0
            if dt < -180:
                self.board.pop(gid, None); self._sched_done.pop(gid, None)
                continue
            if dt <= 0:
                continue
            inside = [o for o in self.pre_offsets if dt <= o]
            if not inside:
                continue
            if min(inside) in self._sched_done.get(gid, ()):
                continue
            due.append((start, gid, min(inside), inside))
        for start, gid, off, inside in sorted(due)[: self.max_sched]:
            self._sched_done.setdefault(gid, set()).update(inside)
            sp = self.board[gid][1]
            st = self.stat[sp]
            st["game_calls"] += 1
            r = self.c.game(gid, line=True)                        # pre-match ladder lives in LineFeed
            if not (r.ok and r.payload and r.payload.get("Value")):
                st["sched_line_empty"] = st.get("sched_line_empty", 0) + 1
                r = self.c.game(gid)                               # fallback: LiveFeed (matches about to start)
            if r.ok and r.payload and r.payload.get("Value"):
                st["sched_ok"] = st.get("sched_ok", 0) + 1
                v = r.payload["Value"]
                v["_sp"] = sp
                v["_off"] = off
                self.tape.append("game", gid, v, r.fetched_ms)

    def _par_fetch(self) -> None:
        """PAR mode: one GetGameZip per target match, as soon as it starts within `prematch_s` (earliest quotes the bettor could take)."""
        now_s = (self._ms / 1000.0) if self._ms else self.now()
        due = []
        for gid, sp in self.live.items():
            if gid in self._par_done:
                continue
            it = self.items.get(gid, (0, {}))[1]
            start = it.get("S")
            if not start or not par_ok(sp, str(it.get("LE") or it.get("L") or "")):
                continue
            if 15 < start - now_s <= self.prematch_s:
                due.append((start, gid))
        for _, gid in sorted(due)[: self.max_prematch]:
            self._par_done.add(gid)
            r = self.c.game(gid)
            st = self.stat[self.live[gid]]
            st["game_calls"] += 1
            if r.ok and r.payload and r.payload.get("Value"):
                v = r.payload["Value"]
                v["_sp"] = self.live[gid]
                self.tape.append("game", gid, v, r.fetched_ms)
                if self.on_par is not None and self.live[gid] in PAR_ALERT:
                    try:
                        from vectiq import par
                        bets = par.evaluate(v, self.live[gid])
                        if bets:
                            self.on_par(gid, v, self.live[gid], bets, (float(v.get("S") or 0) - r.fetched_ms / 1000.0) / 60.0)
                    except Exception:  # an alert problem must never stop the capture
                        log.exception("par hook failed for %s", gid)

    def run(self, minutes: float, interval_s: float = 10.0) -> None:
        end = self.now() + minutes * 60
        while self.now() < end:
            t0 = time.time()
            try:
                self.step()
            except CircuitOpen as exc:
                log.warning("%s", exc)
                time.sleep(10)
            except Exception:
                log.exception("cycle failed")
            if self.now() >= self._rot_at:
                self.rotate()
            time.sleep(max(0.0, interval_s - (time.time() - t0)))
        self.tape.flush()
        self.rotate(final=True)

    def summary(self) -> dict[str, Any]:
        rows = []
        for sp, st in sorted(self.stat.items(), key=lambda kv: -len(kv[1]["games"])):
            rows.append({
                "sport_id": sp, "sport": self.sports.get(sp, "?"), "calls": st["calls"], "fail": st["fail"],
                "kb": round(st["bytes"] / 1024), "distinct_games": len(st["games"]), "live_games": len(st["live_games"]),
                "leagues": len(st["leagues"]), "game_calls": st["game_calls"], "line_games": len(st["line_games"]),
                "sched_ok": st.get("sched_ok", 0), "sched_line_empty": st.get("sched_line_empty", 0),
                **{f"games_with_G{g}": len(st["with_groups"][g]) for g in LADDER_GROUPS},
            })
        return {"line_mix": self.line_mix, "http": dict(self.c.stats), "tape_written": self.tape.written, "tape_skipped": self.tape.skipped,
                "active_sports": sorted(self.active), "sports": rows}

    def write_summary(self, where: Path | None = None) -> Path:
        p = (where or self.out) / "wide_summary.json"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(self.summary(), indent=1, ensure_ascii=False))
        return p
