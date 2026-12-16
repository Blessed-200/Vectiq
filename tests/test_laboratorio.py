import json
import math

from vectiq.feed.schema import MatchState, Quote
from vectiq.signals import laboratorio
from vectiq.signals.lab_live import LabLive

LADDER = [(104.5, 1.70, 2.18, False), (106.5, 1.90, 1.90, False), (108.5, 2.10, 1.72, False)]


def state(gid=1, t=1_800_000_000_000, sets=(), live=False, league="Masters. Rusia"):
    q = []
    for line, over, under, blk in LADDER:
        q += [Quote(gid, "match", 17, "total", "over", line, over, False, blk),
              Quote(gid, "match", 17, "total", "under", line, under, False, blk)]
    return MatchState(gid, None, 0, None, t, "Masters. Russia", 1, "Ana A", "Beto B", None, None, 7, league, live,
                      (0, 0), 0, list(sets), None, q)


def flat_model(threshold=0.0):
    n = len(laboratorio.FEATURES)
    coef = [1.0] + [0.0] * (n - 1)                      # probability = the house's, then tilted by the intercept
    return laboratorio.Model(dict(features=laboratorio.FEATURES, mu=[0.0] * n, sd=[1.0] * n, coef=coef,
                                  intercept=0.4, threshold=threshold))


def test_frozen_model_file_matches_the_code():
    m = laboratorio.Model.load()
    assert 0.0 < m.threshold < 0.5
    assert len(m.coef) == len(laboratorio.FEATURES)


def test_each_stage_is_priced_once_and_china_is_out():
    c = laboratorio.Core()
    assert c.snapshot(1, 0, False, [], LADDER, "Masters. Rusia", "a", "b")
    assert c.snapshot(1, 1000, False, [], LADDER, "Masters. Rusia", "a", "b") == []
    assert c.snapshot(2, 0, False, [], LADDER, "Masters. China", "a", "b") == []
    assert c.snapshot(3, 0, True, [(11, 5)], LADDER, "Masters. Rusia", "a", "b") == []   # opening centre never seen


def test_rating_uses_only_finished_matches():
    c = laboratorio.Core()
    first = c.snapshot(1, 0, False, [], LADDER, "Masters. Rusia", "a", "b")
    assert first[0]["pl"] == 0.0
    c.final(1, 60, 1000)
    assert c.snapshot(2, 2000, False, [], LADDER, "Masters. Rusia", "a", "b")[0]["pl"] < 0


def test_live_sends_once_binds_one_chat_and_settles(tmp_path):
    sent = []
    updates = [{"update_id": 5, "message": {"text": "/start", "chat": {"id": 42, "type": "private"}}},
               {"update_id": 6, "message": {"text": "/start", "chat": {"id": 99, "type": "private"}}}]
    lab = LabLive(tmp_path / "lab.sqlite", token="T", chat_id=None, model=flat_model(),
                  send=lambda txt, chat: sent.append((chat, txt)) or 1, updates=lambda offset: updates)
    lab.tick(1_800_000_000.0)
    assert lab.chat() == "42"
    assert lab._kv("chat") != "42"                      # not readable in the public state file
    assert lab.observe(state()) is not None
    assert lab.observe(state(t=1_800_000_005_000)) is None
    assert [c for c, t in sent if "AZUL-P" not in t] == ["42", "42"]     # la azul: bienvenida + una alerta
    assert lab.db.execute("SELECT COUNT(*) FROM pbets").fetchone()[0] <= 1     # AZUL-P: como mucho una por partido
    lab.reopen()
    assert lab.observe(state(sets=[(11, 4)], live=True, t=1_800_000_300_000)) is None   # one alert per match
    side, line, price = lab.db.execute("SELECT side,line,price FROM bets").fetchone()
    lab.final(1, 70)
    result, pnl = lab.db.execute("SELECT result,pnl FROM bets").fetchone()
    assert result == ("W" if side == "under" else "L")
    assert math.isclose(pnl, price - 1 if result == "W" else -1.0)
    assert json.loads(json.dumps(lab.summary()))["settled"] == 1
    rp = lab.db.execute("SELECT result FROM pbets").fetchall()
    assert all(r[0] in ("W", "L") for r in rp)                 # la rama P también se liquida
    assert lab.summary(table="pbets")["alerts"] == len(rp)


def test_without_token_nothing_is_sent(tmp_path):
    sent = []
    lab = LabLive(tmp_path / "lab.sqlite", token="", chat_id="", model=flat_model(),
                  send=lambda txt, chat: sent.append(txt), updates=lambda offset: [])
    lab.tick(1_800_000_000.0)
    assert lab.observe(state()) is not None and sent == []


def test_player_total_alerts_once_and_settles_on_his_points(tmp_path):
    from vectiq.signals import jugador
    n = 15
    model = jugador.Model(dict(mu=[0.0] * n, sd=[1.0] * n, coef=[1.0] + [0.0] * (n - 1), intercept=0.4, threshold=0.0))
    sent = []
    lab = LabLive(tmp_path / "lab.sqlite", token="T", chat_id="1", model=flat_model(), jmodel=model,
                  send=lambda txt, chat: sent.append(txt) or 1, updates=lambda o: [])
    s = state()
    s.quotes += [Quote(1, "match", 15, "team_total_home", side, 45.5, 1.85, False, False) for side in ("over", "under")]
    assert lab.observe_player(s, s.fetched_ms) is not None
    assert lab.observe_player(s, s.fetched_ms + 5000) is None
    assert "PRUEBA JUGADOR" in sent[0]
    lab.final(1, 70, [(5, 11)] * 4)                       # home scored 20
    side, result = lab.db.execute("SELECT side,result FROM jbets").fetchone()
    assert result == ("W" if side == "under" else "L")


def test_selecta_point_model_is_coherent():
    from vectiq.signals import selecta
    pm = selecta.PointModel(0.0, 1.0, 0.3, 0.15)
    low, high = pm.p_under(0.5, 0.0, [], 90.5), pm.p_under(0.5, 0.0, [], 120.5)
    assert 0 <= low < high <= 1
    assert pm.p_under(0.95, 0.0, [], 100.5) > pm.p_under(0.5, 0.0, [], 100.5)     # mismatch -> shorter match
    assert pm.p_under(0.5, 0.0, [(11, 3)] * 3, 100.5) > pm.p_under(0.5, 0.0, [(12, 10), (10, 12), (12, 10)], 100.5)


def test_selecta_alerts_once_and_settles(tmp_path):
    from vectiq.signals import selecta
    spec = selecta.Model.load().spec
    n = len(spec["coef"])
    model = selecta.Model(dict(spec, mu=[0.0] * n, sd=[1.0] * n, coef=[1.0] + [0.0] * (n - 1), intercept=0.4, threshold=0.0))
    sent = []
    lab = LabLive(tmp_path / "lab.sqlite", token="T", chat_id="1", model=flat_model(9.0), smodel=model,
                  send=lambda txt, chat: sent.append(txt) or 1, updates=lambda o: [])
    lab._kv("sel_t0", "0")                                  # warm-up already done
    lab.observe(state())
    lab.observe(state(t=1_800_000_005_000))
    assert len(sent) == 1 and "SELECTA" in sent[0]
    lab.reopen()
    assert 1 in lab.sel.games
    lab.final(1, 70, [(11, 5)] * 4)
    side, result = lab.db.execute("SELECT side,result FROM sbets").fetchone()
    assert result == ("W" if side == "under" else "L")


def test_niveles_de_la_azul():
    from vectiq.signals.lab_live import tier_of
    assert tier_of(0.65)[0] == "A+" and tier_of(0.60)[0] == "A+"
    assert tier_of(0.59)[0] == "A" and tier_of(0.58)[0] == "A"
    assert tier_of(0.55)[0] == "B" and tier_of(0.54)[0] == "B"
    assert tier_of(0.50)[0] == "C" and tier_of(0.50)[2] == 0.5
