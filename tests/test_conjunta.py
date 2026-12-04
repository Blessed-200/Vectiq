"""Conjunta (signals/conjunta.py): alerts only when a shadow rule is backed by another strategy on the same match and side."""
import dataclasses
import sqlite3

from test_masters import NOW, FakeClient, state

from vectiq.collector import Collector
from vectiq.notify import bankroll, telegram
from vectiq.notify.users import Users
from vectiq.signals import conjunta, masters, sombra, st3
from vectiq.signals.paper import PaperLedger
from vectiq.store.tape import TapeWriter

LAD = ((100.5, 1.62, 2.25), (103.5, 1.85, 1.95), (106.5, 2.20, 1.65))


def ru(**kw):
    s = state(league="Masters. Rusia", **kw)
    return dataclasses.replace(s, league_en="Masters. Russia")


def rated(sb, names=("Norbert Plachta", "Piotr Stepinski"), swr=-200.0):
    for n in names:
        sb.players[n] = [10.0, swr, NOW * 1000]
    return sb


def _shadow_db():
    db = sqlite3.connect(":memory:")
    db.executescript(sombra.SCHEMA)
    conjunta.init(db)
    return db


def _bet(db, rule, gid=1, ts=1_000_000, side="under", price=2.1, result=None):
    pnl = None if result is None else ((price - 1) if result == "W" else -1.0)
    cur = db.execute("INSERT INTO bets(rule,ts_ms,game_id,players,league,k,side,line,price,stake,result,pnl) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                     (rule, ts, gid, "A vs B", "Masters. Russia", 0, side, 100.5, price, 1.0, result, pnl))
    db.commit()
    return cur.lastrowid


def _row(db, bid):
    cols = ("id", "rule", "ts_ms", "game_id", "players", "league", "side", "line", "price")
    return dict(zip(cols, db.execute(f"SELECT {','.join(cols)} FROM bets WHERE id=?", (bid,)).fetchone()))


def test_weights_are_normalised_and_every_rule_has_one():
    assert set(conjunta.WEIGHTS) == {"R1", "R2", "R3", "R4", "R5", "R7", "R10", "R12", "R13", "R37"}
    assert abs(sum(conjunta.WEIGHTS.values()) / 10 - 1.0) < 0.05
    assert all(0.3 <= w <= 1.6 for w in conjunta.WEIGHTS.values())
    assert conjunta.pct_for("R1") > conjunta.pct_for("R12") > 0 and conjunta.pct_for("R99") == 0


def test_confluence_counts_other_rules_same_side_only():
    db = _shadow_db()
    a, _b, _c = _bet(db, "R1"), _bet(db, "R4"), _bet(db, "R7", side="over")
    c, names = conjunta.confluence(db, _row(db, a), {}, None)
    assert c == 2 and names == ["R1", "R4"]                       # the Over bet is the other side: not counted
    _bet(db, "R3", gid=2)
    assert conjunta.confluence(db, _row(db, a), {}, None)[0] == 2   # another match does not count


def test_a_rule_that_fires_more_than_a_minute_later_does_not_back_this_bet():
    db = _shadow_db()
    a = _bet(db, "R1", ts=1_000_000)
    _bet(db, "R4", ts=1_000_000 + 61_000)
    assert conjunta.confluence(db, _row(db, a), {}, None)[0] == 1


def test_real_alert_counts_only_if_it_was_sent_and_on_the_same_side():
    db, st3db, st0db = _shadow_db(), sqlite3.connect(":memory:"), sqlite3.connect(":memory:")
    st3.init_db(st3db)
    st0db.execute("CREATE TABLE bets(game_id INTEGER, side TEXT)")
    st0db.execute("INSERT INTO bets VALUES(1,'under')")
    a = _bet(db, "R4", gid=1)
    assert conjunta.confluence(db, _row(db, a), {"st0": st0db}, st3db)[0] == 1          # ST0 paper bet, no alert sent
    st3db.execute("INSERT INTO alerts VALUES(1,'st0',1000000,7,100.5,2.2)")
    c, names = conjunta.confluence(db, _row(db, a), {"st0": st0db}, st3db)
    assert c == 2 and names == ["R4", "ST0"]
    st0db.execute("UPDATE bets SET side='over'")
    assert conjunta.confluence(db, _row(db, a), {"st0": st0db}, st3db)[0] == 1          # opposite side


def test_fresh_bets_skips_the_ones_already_looked_at():
    db = _shadow_db()
    a, b = _bet(db, "R1"), _bet(db, "R4")
    conjunta.mark(db, _row(db, a), 1, "solo")
    assert [x["id"] for x in conjunta.fresh_bets(db, 1, 0)] == [b]


def test_guard_pauses_on_bad_rolling_roi_and_on_a_bad_day():
    db = _shadow_db()
    now_s = 1_700_000_000.0
    ts = int(now_s * 1000) - 3600_000
    assert conjunta.guard(db, now_s) == (True, "")
    for i in range(conjunta.KILL_WINDOW):                       # a full window of settled alerts, 30 % wins at 2.1: ROI = -0.37
        bid = _bet(db, "R7", gid=100 + i, ts=ts - i, result="W" if i % 10 < 3 else "L")
        conjunta.mark(db, _row(db, bid), 2, "sent", 0.004)
    ok, why = conjunta.guard(db, now_s)
    assert not ok and str(conjunta.KILL_WINDOW) in why
    db2 = _shadow_db()
    for i in range(40):                                          # 40 losses x 0.4 % x weight ~1 = -16 % of the bank today
        bid = _bet(db2, "R4", gid=i, ts=ts + i, result="L")
        conjunta.mark(db2, _row(db2, bid), 2, "sent", 0.004)
    ok, why = conjunta.guard(db2, now_s)
    assert not ok and "día" in why


def test_conjunta_alert_settles_the_bank_of_a_user_and_the_owner_from_the_shadow_book():
    sdb, db3 = _shadow_db(), sqlite3.connect(":memory:")
    bid = _bet(sdb, "R4", gid=5, result="W", price=2.0)
    kind = conjunta.kind_of(bid)
    assert bankroll.stc_id(kind) == bid and bankroll.stc_id("st5") is None and bankroll.stc_id("stcx") is None
    bankroll.record_quote(db3, 5, kind, 2_000_000, 10.0)
    bank, n, _ = bankroll.tracked_bank(100.0, 1.0, db3, None, None, sdb)
    assert n == 1 and abs(bank - 110.0) < 1e-9                  # +1.0 unit x $10
    bank, n, _ = bankroll.tracked_bank(100.0, 1.0, db3, None, None, None)
    assert n == 0 and bank == 100.0                             # no shadow book: ignored, never misread as an ST3 result
    us = Users()
    us.register("9", "Ana")
    us.approve("9", True)
    u = us.get("9")
    u.update(bank=50.0, bank_ts=0.0)
    us.record(u, 5, kind, 2_000_000, 4.0)
    assert abs(us.bank(u, {"stc": sdb}) - 54.0) < 1e-9


def test_open_conjunta_alert_shows_in_the_status_snapshot():
    sdb, db3 = _shadow_db(), sqlite3.connect(":memory:")
    bid = _bet(sdb, "R4", gid=5)
    q = [(5, conjunta.kind_of(bid), (NOW - 100) * 1000, 3.0)]
    snap = bankroll.snapshot(100.0, NOW - 600, q, {"bet": db3, "stc": sdb}, set(), NOW)
    assert snap["open_n"] == 1 and snap["in_play"] == 3.0


def test_message_head():
    al = dict(id=1, rule="R4", ts_ms=NOW * 1000, game_id=1, players="Norbert Plachta vs Piotr Stepinski", league="Masters. Russia",
              side="under", line=100.5, price=2.25, c=3, names=["R4", "R7", "ST0"], min_price=2.20)
    txt = telegram.format_stc(al, 100.0, 0.005, "https://x")
    assert "🟤" in txt and "🟡" not in txt                       # yellow is the PREPÁRATE alert
    assert "CONJUNTA · R4" in txt and "Coinciden (3)" in txt and "MENOS DE 100.5 @ 2.25" in txt and "(mín 2.20)" in txt and "R4 + R7 + ST0" in txt
    assert "MÁS DE" in telegram.format_stc(dict(al, side="over"), 100.0, 0.005, "https://x")


def _col(tmp_path, sb, sent, priv, alerts="st0,stc", users=None):
    st3l, st0l = PaperLedger(tmp_path / "st3.sqlite", 100.0), PaperLedger(tmp_path / "st0.sqlite", 100.0)
    return Collector(FakeClient(), TapeWriter(tmp_path / "t"), None, mledger=PaperLedger(tmp_path / "m.sqlite", 100.0),
                     book=masters.MastersBook.from_seed(), st3_ledger=st3l, st0_ledger=st0l, alerts=alerts, notify=lambda m: True,
                     notify_alert=lambda m, b=None, silent=False: sent.append(m) or 7, users=users,
                     send_to=lambda cid, t, b=None, silent=False: priv.append((cid, t)) or 1, alert_chat="1", sombra=sb)


def _user():
    us = Users()
    us.register("9", "Ana")
    us.approve("9", True)
    us.get("9").update(bank=100.0, bank_ts=0.0)
    return us


def test_end_to_end_a_rule_backed_by_st0_is_alerted_to_the_private_user_and_recorded(tmp_path):
    sent, priv = [], []
    sb = rated(sombra.Sombra(":memory:", seed=None))
    col = _col(tmp_path, sb, sent, priv, users=_user())
    s = ru(lines=LAD)
    col._masters(s, NOW)                                         # real ST0 alert first, like the step() order
    col._sombra_obs(s, "item")
    col._stc_run(NOW)
    rows = sb.db.execute("SELECT rule,c,status,pct FROM conj ORDER BY bet_id").fetchall()
    assert rows and all((r[2] in ("sent", "grouped")) == (r[1] >= 2) for r in rows)      # backed (c>=2) = alerted; alone = silent
    sent_rows = [r for r in rows if r[2] == "sent"]
    grouped = [r for r in rows if r[2] == "grouped"]
    sides = {r[0]: r[1] for r in sb.db.execute("SELECT c.bet_id,b.side FROM conj c JOIN bets b ON b.id=c.bet_id WHERE c.status IN ('sent','grouped')")}
    assert len(sent_rows) == len({v for v in sides.values()}) and grouped          # ONE alert per side; the other rules ride in it
    expected = sum(conjunta.pct_for(r[0]) for r in rows if r[2] in ("sent", "grouped"))
    assert abs(sum(r[3] for r in sent_rows) - expected) < 1e-12                     # the alert carries the summed stake
    stc_msgs = [t for cid, t in priv if "CONJUNTA" in t]
    assert len(stc_msgs) == len(sent_rows) and "ST0" in stc_msgs[0] and "🟤" in stc_msgs[0]
    quoted = {r[0] for r in col.st3.db.execute("SELECT kind FROM quoted")}
    assert {conjunta.kind_of(b) for (b,) in sb.db.execute("SELECT bet_id FROM conj WHERE status='sent'")} <= quoted
    n = len(sent_rows)
    col._stc_run(NOW + 5)                                        # nothing new: no second alert
    col._masters(s, NOW + 5)
    col._sombra_obs(s, "item")
    col._stc_run(NOW + 5)
    assert len([t for cid, t in priv if "CONJUNTA" in t]) == n


def test_a_lone_rule_is_not_alerted(tmp_path):
    sent, priv = [], []
    sb = rated(sombra.Sombra(":memory:", seed=None))
    col = _col(tmp_path, sb, sent, priv, alerts="stc", users=_user())        # no real strategy alerts: every rule is alone or only backed by rules
    s = ru(lines=LAD)
    col._sombra_obs(s, "item")
    col._stc_run(NOW)
    st = {r[0]: r[1] for r in sb.db.execute("SELECT rule,status FROM conj")}
    # rules are backed by each other when several fire together; the ones that fired alone are 'solo' and silent
    assert all(v in ("sent", "grouped", "solo") for v in st.values())
    for rule, status in st.items():
        c = sb.db.execute("SELECT c FROM conj WHERE rule=?", (rule,)).fetchone()[0]
        assert (status in ("sent", "grouped")) == (c >= 2)


def test_off_switch_and_missing_alert_flag_send_nothing(tmp_path, monkeypatch):
    for alerts, env in (("st0", "1"), ("st0,stc", "0")):
        monkeypatch.setenv("VECTIQ_STC", env)
        sent, priv = [], []
        d = tmp_path / f"{alerts}{env}"
        d.mkdir()
        sb = rated(sombra.Sombra(":memory:", seed=None))
        col = _col(d, sb, sent, priv, alerts=alerts, users=_user())
        s = ru(lines=LAD)
        col._masters(s, NOW)
        col._sombra_obs(s, "item")
        col._stc_run(NOW)
        assert not [t for cid, t in priv if "CONJUNTA" in t]


def test_old_shadow_bets_are_never_alerted(tmp_path):
    sent, priv = [], []
    sb = rated(sombra.Sombra(":memory:", seed=None))
    col = _col(tmp_path, sb, sent, priv, users=_user())
    s = ru(lines=LAD)
    col._masters(s, NOW)
    col._sombra_obs(s, "item")
    col._stc_run(NOW + 600)                                      # looked at 10 minutes late: stale price
    assert not [t for cid, t in priv if "CONJUNTA" in t]
    assert {r[0] for r in sb.db.execute("SELECT status FROM conj")} == {"stale"}


def test_a_broken_conjunta_never_stops_the_collector(tmp_path):
    sent, priv = [], []

    class Broken(sombra.Sombra):
        pass

    sb = rated(Broken(":memory:", seed=None))
    col = _col(tmp_path, sb, sent, priv, users=_user())
    s = ru(lines=LAD)
    col._masters(s, NOW)
    col._sombra_obs(s, "item")
    sb.db.execute("DROP TABLE bets")                             # break the shadow book under it
    col._stc_run(NOW)                                            # must not raise


def test_group_alerts_one_per_side_heaviest_rule_leads_and_stakes_add():
    b = lambda i, rule, side: dict(id=i, rule=rule, side=side)  # noqa: E731
    out = conjunta.group_alerts([(b(1, "R12", "under"), 2, ["R12", "ST0"]), (b(2, "R1", "under"), 3, ["R1", "R12", "ST0"]), (b(3, "R7", "over"), 2, ["R7", "ST3"])])
    by = {o["rep"]["side"]: o for o in out}
    assert len(out) == 2 and by["under"]["rep"]["rule"] == "R1" and by["under"]["c"] == 3
    assert abs(by["under"]["pct"] - (conjunta.pct_for("R1") + conjunta.pct_for("R12"))) < 1e-12 and len(by["under"]["members"]) == 2
