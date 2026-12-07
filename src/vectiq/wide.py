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
                 clock: Callable[[], float] = time.time) -> None:
        self.c = client
        self.sports = dict(sports or SPORT_IDS)
        self.tape = TapeWriter(Path(out) / "tape")
        self.out = Path(out)
        self.game_budget, self.rediscover_s, self.line_every_s = game_budget, rediscover_s, line_every_s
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
    def _list(self, sport: int, line: bool = False) -> list[dict[str, Any]]:
        r = self.c.line_list(sport, 400) if line else self.c.live_list(sport, 250)
        st = self.stat[sport]
        st["calls"] += 1
        st["bytes"] += r.size
        if not r.ok or not r.payload:
            st["fail"] += 1
            return []
        items = r.payload.get("Value") or []
        for it in items:
            gid = int(it["I"])
            it["_sp"] = sport
            self.tape.append("line" if line else "item", gid, it, r.fetched_ms)
            if line:
                st["line_games"].add(gid)
                continue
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
            time.sleep(max(0.0, interval_s - (time.time() - t0)))
        self.tape.close()
        self.write_summary()

    def summary(self) -> dict[str, Any]:
        rows = []
        for sp, st in sorted(self.stat.items(), key=lambda kv: -len(kv[1]["games"])):
            rows.append({
                "sport_id": sp, "sport": self.sports.get(sp, "?"), "calls": st["calls"], "fail": st["fail"],
                "kb": round(st["bytes"] / 1024), "distinct_games": len(st["games"]), "live_games": len(st["live_games"]),
                "leagues": len(st["leagues"]), "game_calls": st["game_calls"], "line_games": len(st["line_games"]),
                **{f"games_with_G{g}": len(st["with_groups"][g]) for g in LADDER_GROUPS},
            })
        return {"http": dict(self.c.stats), "tape_written": self.tape.written, "tape_skipped": self.tape.skipped,
                "active_sports": sorted(self.active), "sports": rows}

    def write_summary(self) -> Path:
        p = self.out / "wide_summary.json"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(self.summary(), indent=1, ensure_ascii=False))
        return p
