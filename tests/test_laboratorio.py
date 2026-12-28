import json
import math
from datetime import datetime, timezone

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
    lab = LabLive(tmp_path / "lab.sqlite", token="T", chat_id=None, model=flat_model(), legacy_send=True,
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


def test_tool_recent_report_compares_closed_days_and_reports_risk(tmp_path):
    lab = LabLive(tmp_path / "recent.sqlite", token="", chat_id="", model=flat_model())
    day26 = int(datetime(2026, 12, 26, 11, tzinfo=timezone.utc).timestamp() * 1000)
    day27 = day26 + 86_400_000
    day28 = day27 + 86_400_000
    lab.db.executemany(
        "INSERT INTO hbets(id,game_id,ts_ms,rule,price,mult,status,sent,result,pnl) "
        "VALUES(?,?,?,?,?,?,?,?,?,?)",
        [
            (1, 101, day26 + 100, "st0", 2.0, 1.5, "ok", 1, "W", 1.5),
            (2, 102, day26 + 200, "st3", 2.0, 1.0, "fuera: puntaje bajo", 0, "L", -1.0),
            (3, 103, day27 + 100, "st0", 2.0, 0.75, "ok", 1, "L", -0.75),
            (4, 104, day27 + 200, "st5", 3.0, 1.0, "fuera: set ya iniciado", 0, "W", 2.0),
            (5, 105, day28 + 100, "st0", 2.0, 1.0, "ok", 1, "W", 1.0),
        ],
    )
    lab.db.commit()

    report = lab.tool_recent_report(day28 + 3_600_000, days=2)

    assert "26/12–27/12" in report
    assert "Herramienta: <b>2</b> liquidadas · 50.0% acierto · ROI +0.0%" in report
    assert "Candidatas ST capturadas: <b>4</b> liquidadas · 50.0% acierto · ROI +25.0%" in report
    assert "caída máx. 1.0 vs 2.0 u, racha perdedora 1 vs 2" in report
    assert "Partidos únicos: herramienta 2" in report
    assert "enviadas 2/2" in report
    assert "stake por nivel simulado" in report
    assert "28/12" not in report


def test_resumen_command_sends_recent_daily_comparison(tmp_path):
    sent = []
    lab = LabLive(
        tmp_path / "command.sqlite",
        token="T",
        chat_id="42",
        model=flat_model(),
        send=lambda text, chat: sent.append(text) or 1,
        updates=lambda offset: [
            {"update_id": 1, "message": {"text": "/resumen", "chat": {"id": 42}}}
        ],
    )

    lab._poll()

    assert len(sent) == 2
    assert "RESUMEN · desde el inicio" in sent[0]
    assert "PRUEBA vs operación" in sent[1]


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
    lab = LabLive(tmp_path / "lab.sqlite", token="T", chat_id="1", model=flat_model(), jmodel=model, legacy_send=True,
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
    lab = LabLive(tmp_path / "lab.sqlite", token="T", chat_id="1", model=flat_model(9.0), smodel=model, legacy_send=True,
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
    assert tier_of(0.50)[0] == "C" and tier_of(0.50)[2] == 0.75


# ---------------------------------------------------------------- herramienta única
from types import SimpleNamespace
from vectiq.signals import herramienta


def test_decide_rules():
    d = herramienta.decide
    assert d("st5", 2, 0.60, [])[:2] == (False, "fuera: set ya iniciado")           # set iniciado: no ejecutable
    assert d("st0", 0, 0.40, [])[:2] == (False, "fuera: puntaje bajo")
    assert d("st0", 0, None, []) == (True, "ok", 1, 1.0)                              # sin puntaje se conserva
    assert d("st0", 0, 0.62, []) == (True, "ok", 1, 1.5)                              # escalera suave A+
    first = [dict(rule="st0", prob=0.56, mult=1.0)]
    assert d("st3", 0, 0.58, first) == (True, "ok", 2, 1.25)                           # 2ª: puntaje no baja
    assert d("st3", 0, 0.55, first)[:2] == (False, "fuera: el puntaje bajó")
    assert d("st0", 0, 0.60, first)[:2] == (False, "fuera: misma regla")
    two = first + [dict(rule="st3", prob=0.58, mult=1.25)]
    assert d("st5", 0, 0.70, two)[:2] == (False, "fuera: tope 2 por partido")
    big = [dict(rule="st0", prob=0.61, mult=2.5)]
    assert d("st3", 0, 0.70, big)[3] == 0.5                                           # tope 3 u por partido


def tool_lab(tmp_path, sent):
    return LabLive(tmp_path / "lab.sqlite", token="T", chat_id="1", model=flat_model(9.0),   # la azul nunca alerta sola
                   send=lambda txt, chat: sent.append(txt) or 1, updates=lambda o: [])


def test_tool_candidate_is_scored_alerted_and_settled(tmp_path):
    sent = []
    lab = tool_lab(tmp_path, sent)
    s0 = state()
    al = SimpleNamespace(line=104.5, price=2.18, inplay=(0, 0))
    lab.st_bet("st0", s0, al)                       # el colector lo llama ANTES de observe()
    assert lab.pending
    lab.observe(s0)                                 # observe crea el partido y luego resuelve la candidata
    assert not lab.pending
    row = lab.db.execute("SELECT rule,status,prob,mult,sent FROM hbets").fetchone()
    assert row[0] == "st0" and row[1] == "ok" and row[2] is not None and row[4] == 1
    assert len(sent) == 1 and "UNDER 104.5" in sent[0] and "<code>Ana A</code>" in sent[0] and "<blockquote expandable>" in sent[0]   # nombres copiables
    lab.final(1, 70)
    result, pnl, mult = lab.db.execute("SELECT result,pnl,mult FROM hbets").fetchone()
    assert result == "W" and math.isclose(pnl, mult * 1.18)
    m = lab.tool_summary()
    assert m["alerts"] == 1 and m["won"] == 1 and "RESUMEN" in lab.tool_report("x", m)


def test_tool_drops_inplay_and_does_not_touch_the_model_state(tmp_path):
    sent = []
    lab = tool_lab(tmp_path, sent)
    s0 = state()
    lab.observe(s0)
    seen_before = list(lab.core.games[1]["seen"])
    s1 = state(sets=[(11, 4)], live=True, t=1_800_000_300_000)
    lab.st_bet("st5", s1, SimpleNamespace(line=104.5, price=2.18, inplay=(3, 1)))      # set en curso con puntos jugados
    lab.observe(s1)
    assert lab.db.execute("SELECT status FROM hbets").fetchone()[0] == "fuera: set ya iniciado"
    assert not sent
    assert lab.core.games[1]["seen"][:len(seen_before)] == seen_before                 # el modelo azul no se alteró


def test_tool_second_alert_only_from_other_rule_and_max_two(tmp_path):
    sent = []
    lab = tool_lab(tmp_path, sent)
    s0 = state()
    lab.st_bet("st0", s0, SimpleNamespace(line=104.5, price=2.18, inplay=(0, 0)))
    lab.observe(s0)
    s1 = state(sets=[(11, 4)], live=True, t=1_800_000_300_000)
    lab.st_bet("st3", s1, SimpleNamespace(line=104.5, price=2.18, inplay=(0, 0)))
    lab.observe(s1)
    st = [r[0] for r in lab.db.execute("SELECT status FROM hbets ORDER BY id")]
    assert st[0] == "ok" and st[1] in ("ok", "fuera: el puntaje bajó")                # depende del puntaje de la etapa 1
    lab.st_bet("st3", s1, SimpleNamespace(line=104.5, price=2.18, inplay=(0, 0)))      # misma regla otra vez: ignorada
    lab.observe(s1)
    assert lab.db.execute("SELECT COUNT(*) FROM hbets WHERE rule='st3'").fetchone()[0] == 1


def test_legacy_tests_stay_silent_by_default(tmp_path):
    sent = []
    lab = LabLive(tmp_path / "lab.sqlite", token="T", chat_id="1", model=flat_model(), send=lambda t, c: sent.append(t) or 1,
                  updates=lambda o: [])
    assert lab.observe(state()) is not None                                           # la azul sigue registrando en papel
    assert sent == [] and lab.db.execute("SELECT COUNT(*) FROM bets").fetchone()[0] == 1


def test_card_is_clean_and_balance_sizes_the_stake(tmp_path):
    sent = []
    updates = [{"update_id": 1, "message": {"text": "/start", "chat": {"id": 42, "type": "private"}}},
               {"update_id": 2, "message": {"text": "/saldo 1000", "chat": {"id": 42, "type": "private"}}},
               {"update_id": 3, "message": {"text": "/unidad 2", "chat": {"id": 42, "type": "private"}}}]
    lab = LabLive(tmp_path / "lab.sqlite", token="T", chat_id=None, model=flat_model(9.0),
                  send=lambda txt, chat: sent.append(txt) or 1, updates=lambda o: updates)
    lab.tick(1_800_000_000.0)
    assert lab.balance() == 1000.0 and lab.unit_pct() == 2.0
    assert lab._kv("bal0") != "100000"                                  # el saldo no queda legible en el archivo público
    s0 = state()
    lab.st_bet("st0", s0, SimpleNamespace(line=104.5, price=2.18, inplay=(0, 0)))
    lab.observe(s0)
    card = sent[-1]
    top, _, detail = card.partition("<blockquote expandable>")
    assert "Apuesta <b>" in top and "(" in top and "UNDER 104.5" in top and "Nivel" not in top and "ST0" not in top
    assert "Nivel" in detail and "ST0" in detail                         # lo técnico va plegado abajo
    mult = lab.db.execute("SELECT mult FROM hbets").fetchone()[0]
    assert f"{mult * 0.02 * 1000:,.2f}" in top                           # stake = x × 2 % del saldo
    lab.final(1, 70)                                                      # gana: el saldo sube
    assert lab.balance() > 1000.0


def test_plain_fallback_when_the_collapsible_block_is_rejected(tmp_path):
    sent = []
    def snd(txt, chat):
        sent.append(txt)
        return None if "<blockquote" in txt else 1
    lab = LabLive(tmp_path / "lab.sqlite", token="T", chat_id="1", model=flat_model(9.0), send=snd, updates=lambda o: [])
    s0 = state()
    lab.st_bet("st0", s0, SimpleNamespace(line=104.5, price=2.18, inplay=(0, 0)))
    lab.observe(s0)
    assert "<blockquote" in sent[0] and "<i>" in sent[-1] and lab.db.execute("SELECT sent FROM hbets").fetchone()[0] == 1


def test_reply_with_taken_price_measures_real_roi(tmp_path):
    sent = []
    ids = iter(range(100, 200))
    box = {"u": [{"update_id": 1, "message": {"text": "/start", "chat": {"id": 42, "type": "private"}}}]}
    def snd(txt, chat):
        sent.append(txt)
        return next(ids)
    lab = LabLive(tmp_path / "lab.sqlite", token="T", chat_id=None, model=flat_model(9.0), send=snd, updates=lambda o: box["u"])
    lab.tick(1_800_000_000.0)
    s0 = state()
    lab.st_bet("st0", s0, SimpleNamespace(line=104.5, price=2.18, inplay=(0, 0)))
    lab.observe(s0)
    mid = lab.db.execute("SELECT mid FROM hbets").fetchone()[0]
    assert mid is not None and "responde a este mensaje" in sent[-1]
    box["u"] = [{"update_id": 2, "message": {"text": "2,06", "chat": {"id": 42, "type": "private"}, "reply_to_message": {"message_id": mid}}}]
    lab.tick(1_800_000_100.0)
    assert lab.db.execute("SELECT taken FROM hbets").fetchone()[0] == 2.06 and "Anotado" in sent[-1]
    lab.final(1, 70)
    assert "Tu cuota real" in lab.tool_report("x", lab.tool_summary()) and "-0.12" in lab.real_price_line()
