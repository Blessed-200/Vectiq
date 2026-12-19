from vectiq.feed.client import Response
from vectiq.store.tape import iter_tape
from vectiq.wide import WideCapture


class FakeClient:
    def __init__(self):
        self.stats = {"calls": 0, "ok": 0, "fail": 0, "bytes": 0}
        self.calls = []

    def _r(self, payload):
        self.stats["calls"] += 1
        return Response(True, 200, payload, 5.0, 100, 1_700_000_000_000)

    def live_list(self, sport=10, count=100, lng="es"):
        self.calls.append(("live", sport))
        if sport == 3:
            return self._r({"Success": True, "Value": [
                {"I": 11, "L": "NBA 2K", "LE": "NBA 2K27. Cyber League", "SC": {"FS": {"S1": 1, "S2": 0}, "PS": []},
                 "E": [{"G": 17, "T": 9, "C": 1.9, "P": 202.5}]},
                {"I": 12, "L": "X", "SC": {}, "E": [], "AE": [{"G": 2, "ME": [{"G": 2, "T": 7, "C": 1.9}]}]}]})
        if sport == 99:
            return Response(False, 403, None, 1.0, 0, 1_700_000_000_000, "http 403")
        return self._r({"Success": True, "Value": []})

    def line_list(self, sport=10, count=400, lng="es"):
        self.calls.append(("line", sport))
        return self._r({"Success": True, "Value": [{"I": 21, "SC": {}, "E": []}] if sport == 3 else []})

    def game(self, gid, lng="es", line=False):
        self.calls.append(("game", gid))
        return self._r({"Success": True, "Value": {"I": gid, "GE": [{"G": 17, "E": [[{"T": 9}]]}], "SC": {}}})


def test_discovery_then_cycle_records_everything(tmp_path):
    t = [1000.0]
    w = WideCapture(FakeClient(), tmp_path, sports={3: "Basketball", 4: "Tennis", 99: "X"}, game_budget=1, clock=lambda: t[0])
    w.step()                                   # discovery pass
    assert w.active == {3}
    t[0] += 20
    w.step()                                   # normal cycle: list, line, one game call
    kinds = [c[0] for c in w.c.calls]
    assert "line" in kinds and kinds.count("game") == 1
    w.tape.flush(); w.write_summary()
    recs = list(iter_tape(tmp_path))
    assert {r["k"] for r in recs} == {"item", "line", "game"}
    assert all(r["d"]["_sp"] == 3 for r in recs)
    s = w.summary()
    row = [r for r in s["sports"] if r["sport_id"] == 3][0]
    assert row["distinct_games"] == 2 and row["live_games"] == 1
    assert row["games_with_G17"] >= 1 and row["games_with_G2"] == 1
    assert [r for r in s["sports"] if r["sport_id"] == 99][0]["fail"] == 1


def test_game_budget_rotates_least_recent(tmp_path):
    t = [1000.0]
    w = WideCapture(FakeClient(), tmp_path, sports={3: "Basketball"}, game_budget=1, clock=lambda: t[0])
    w.step(); t[0] += 20; w.step(); t[0] += 20; w.step()
    fetched = [c[1] for c in w.c.calls if c[0] == "game"]
    assert set(fetched) == {11, 12}            # both matches get their turn


class VanishingClient(FakeClient):
    """Sport 3 lists match 11 for the first polls, then it disappears (the match is over)."""
    def __init__(self):
        super().__init__(); self.n = 0

    def live_list(self, sport=10, count=100, lng="es"):
        if sport == 3:
            self.n += 1
            self.calls.append(("live", sport))
            vals = [{"I": 11, "SC": {"FS": {"S1": 50, "S2": 40}}, "E": [{"G": 17, "T": 9, "C": 1.9, "P": 90.5}]}] if self.n <= 2 else []
            return self._r({"Success": True, "Value": vals})
        return super().live_list(sport, count, lng)


def test_gone_record_marks_finished_match(tmp_path):
    t = [1000.0]
    w = WideCapture(VanishingClient(), tmp_path, sports={3: "Basketball", 4: "Tennis"}, game_budget=0, absent_polls=2,
                    rediscover_s=1e9, clock=lambda: t[0])
    for _ in range(6):                           # discovery, then cycles; the match vanishes after poll 2
        w.step(); t[0] += 20
    w.tape.flush()
    gone = [r for r in iter_tape(tmp_path) if r["k"] == "gone"]
    assert len(gone) == 1 and gone[0]["id"] == 11
    assert gone[0]["d"]["SC"]["FS"] == {"S1": 50, "S2": 40}      # the last known state travels with the marker


def test_failed_list_does_not_mark_matches_gone(tmp_path):
    t = [1000.0]
    c = FakeClient()
    w = WideCapture(c, tmp_path, sports={3: "Basketball"}, game_budget=0, absent_polls=1, rediscover_s=1e9, clock=lambda: t[0])
    w.step(); t[0] += 20
    c.live_list = lambda sport=10, count=100, lng="es": Response(False, 500, None, 1.0, 0, 1_700_000_000_000, "http 500")
    w.step(); w.step(); w.tape.flush()
    assert not [r for r in iter_tape(tmp_path) if r["k"] == "gone"]


def test_rotation_hands_each_chunk_to_the_publisher(tmp_path):
    t = [1000.0]
    got = []
    w = WideCapture(FakeClient(), tmp_path, sports={3: "Basketball"}, game_budget=0, rotate_every_s=30,
                    on_chunk=lambda d: got.append(d), clock=lambda: t[0])
    w.step(); t[0] += 40; w.rotate(); w.step(); t[0] += 20
    w.rotate(final=True)
    assert len(got) == 2 and got[0] != got[1]
    assert (got[1] / "wide_summary.json").exists()


class ResultsClient(VanishingClient):
    def __init__(self):
        super().__init__(); self.res_calls = []

    def live_list(self, sport=10, count=100, lng="es"):
        r = super().live_list(sport, count, lng)
        if sport == 3 and r.payload and r.payload["Value"]:
            r.payload["Value"][0].update({"LI": 555, "S": 1_800_000_123})
        return r

    def results(self, champ_id, date_from, date_to, lng="es"):
        self.res_calls.append((champ_id, date_from, date_to))
        return self._r({"count": 1, "items": [{"id": 11, "score": "50:40"}]})


def test_results_service_is_asked_for_finished_leagues(tmp_path):
    t = [1000.0]
    c = ResultsClient()
    w = WideCapture(c, tmp_path, sports={3: "Basketball"}, game_budget=0, absent_polls=2, rediscover_s=1e9, clock=lambda: t[0])
    for _ in range(5):
        w.step(); t[0] += 20
    assert not c.res_calls                                    # too early: waits 4 min after the match left the list
    t[0] += 300; w.step()
    assert c.res_calls == [(555, 1_800_000_123 - 1_800_000_123 % 86400, 1_800_000_123 - 1_800_000_123 % 86400 + 86400)]
    w.tape.flush()
    assert [r for r in iter_tape(tmp_path) if r["k"] == "result"][0]["d"]["payload"]["items"][0]["score"] == "50:40"


class ParClient(FakeClient):
    """Badminton board: a CB 26 match starting in 5 min, one starting in 40 min, a women's CB match in 5 min, a real tournament in 5 min."""
    def live_list(self, sport=10, count=100, lng="es"):
        self.calls.append(("live", sport))
        if sport == 16:
            now = 1_700_000_000
            return self._r({"Success": True, "Value": [
                {"I": 31, "LE": "CB 26. Champions League", "S": now + 300, "SC": {}, "E": []},
                {"I": 32, "LE": "CB 26. Champions League", "S": now + 2400, "SC": {}, "E": []},
                {"I": 33, "LE": "CB 26. Champions League. Women", "S": now + 300, "SC": {}, "E": []},
                {"I": 34, "LE": "Odisha Masters", "S": now + 300, "SC": {}, "E": []}]})
        return self._r({"Success": True, "Value": []})


def test_par_mode_fetches_each_target_match_once_inside_the_window(tmp_path):
    from vectiq.wide import PAR_SPORTS
    t = [1000.0]
    w = WideCapture(ParClient(), tmp_path, sports={16: PAR_SPORTS[16]}, prematch_s=900, line_every_s=1e18, clock=lambda: t[0])
    w.step(); t[0] += 20; w.step(); t[0] += 20; w.step()
    fetched = [c[1] for c in w.c.calls if c[0] == "game"]
    assert fetched == [31, 34]                   # men's CB + the real tournament inside the window (not the women's CB, not the one in 40 min), once each
    assert not [c for c in w.c.calls if c[0] == "line"]


def _par_game(gid):
    def ge(g, es): return {"G": g, "E": [[{"T": t, "C": c} for t, c in es]]}
    sets = [{"PN": f"{k} Set", "GE": [ge(22, [(182, 1.57), (183, 2.40)]), ge(1, [(1, 1.9), (3, 1.9)])]} for k in (1, 2)]
    return {"I": gid, "O1": "A", "O2": "B", "LE": "Masters. Russia", "S": 1_700_000_300, "GE": [], "SG": sets, "SC": {}}


class ParTT(FakeClient):
    def live_list(self, sport=10, count=100, lng="es"):
        self.calls.append(("live", sport))
        if sport == 10:
            return self._r({"Success": True, "Value": [{"I": 41, "LE": "Masters. Russia", "S": 1_700_000_300, "SC": {}, "E": []}]})
        return self._r({"Success": True, "Value": []})

    def game(self, gid, lng="es", line=False):
        self.calls.append(("game", gid))
        return self._r({"Success": True, "Value": _par_game(gid)})


def test_par_evaluate_and_hook(tmp_path, monkeypatch):
    from vectiq import par, wide as wide_mod
    assert wide_mod.PAR_ALERT == frozenset()                                       # no sport alerts by default (mapping retracted)
    monkeypatch.setattr(wide_mod, "PAR_ALERT", frozenset({10}))                    # the hook mechanism itself still works when enabled
    bets = par.evaluate(_par_game(1), 10)
    assert [b["set"] for b in bets] == [1, 2] and bets[0]["price"] == 2.40
    assert 0.62 < bets[0]["p"] < 0.64 and 0.5 < bets[0]["ev"] < 0.53            # 2.40 x 0.633 - 1
    assert "PAR" in par.format_alert(_par_game(1), 10, bets, 5.0) and "@2.40" in par.format_alert(_par_game(1), 10, bets, 5.0)
    assert par.evaluate({"SG": [{"PN": "1 Set", "GE": [{"G": 22, "E": [[{"T": 183, "C": 1.9}]]}]}]}, 10) == []   # price below 2.0: no bet
    got = []
    t = [1000.0]
    w = WideCapture(ParTT(), tmp_path, sports={10: "TT"}, prematch_s=900, line_every_s=1e18, clock=lambda: t[0],
                    on_par=lambda gid, game, sp, b, mins: got.append((gid, sp, len(b), round(mins))))
    w.step(); t[0] += 20; w.step(); t[0] += 20; w.step()
    assert got == [(41, 10, 2, 5)]                                                # alerted once, 5 min before the start


class RealClient(FakeClient):
    """Pre-match board with three matches: one in 5 h, one in 90 min, one that starts in 8 min; plus one already started."""
    def live_list(self, sport=10, count=100, lng="es"):
        self.calls.append(("live", sport))
        return self._r({"Success": True, "Value": []})

    def line_list(self, sport=10, count=400, lng="es"):
        self.calls.append(("line", sport))
        if sport != 1:
            return self._r({"Success": True, "Value": []})
        base = 1_700_000_000
        return self._r({"Success": True, "Value": [
            {"I": 51, "S": base + 300 * 60, "SC": {}, "E": []},
            {"I": 52, "S": base + 90 * 60, "SC": {}, "E": []},
            {"I": 53, "S": base + 8 * 60, "SC": {}, "E": []},
            {"I": 54, "S": base - 30 * 60, "SC": {}, "E": []}]})


def test_real_mode_fetches_full_ladder_once_per_distance_to_kickoff(tmp_path):
    from vectiq.wide import REAL_OFFSETS_MIN
    t = [1000.0]
    w = WideCapture(RealClient(), tmp_path, sports={1: "Football"}, pre_offsets=REAL_OFFSETS_MIN, clock=lambda: t[0])
    w.active = {1}; w._disc_at = t[0]
    for _ in range(3):
        w.step(); t[0] += 20
    fetched = sorted(c[1] for c in w.c.calls if c[0] == "game")
    # 51 (5 h): window 480 only; 52 (90 min): window 120 only (the 480 one is marked done); 53 (8 min): window 12 only; 54 already started: nothing
    assert fetched == [51, 52, 53]
    w.tape.flush()
    recs = [r for r in iter_tape(tmp_path) if r["k"] == "game"]
    assert {r["id"]: r["d"]["_off"] for r in recs} == {51: 480.0, 52: 120.0, 53: 12.0}
    # time passes: 51 enters the 120 window, then the 12 window; 52 enters the 12 window -> each fetched again exactly once per window
    w.c.calls.clear()
    w.c.stats = {"calls": 0, "ok": 0, "fail": 0, "bytes": 0}
    w._ms = int((1_700_000_000 + 190 * 60) * 1000)       # 51 now has 110 min left (inside its 120 window); 52 and 53 already started
    w._sched_fetch()
    again = sorted(c[1] for c in w.c.calls if c[0] == "game")
    assert again == [51]                                   # 51 now inside its 120-min window
