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

    def game(self, gid, lng="es"):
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
    w.tape.close(); w.write_summary()
    recs = list(iter_tape(tmp_path / "tape"))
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
