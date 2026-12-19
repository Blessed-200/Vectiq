"""Command line entry point: ``python -m vectiq <command>``."""
from __future__ import annotations

import argparse
import json
import logging
import os
import subprocess
import time
from pathlib import Path

from vectiq.collector import Collector
from vectiq.notify import telegram
from vectiq.notify.session import Session
from vectiq.notify.users import Users
from vectiq.signals.calibra import Calibra
from vectiq.signals.masters import MastersBook
from vectiq.feed.client import BetwinnerClient
from vectiq.signals.paper import PaperLedger
from vectiq.signals.lab_live import LabLive
from vectiq.signals.sombra import Sombra
from vectiq.store.tape import TapeWriter

DEFAULT_BASES = ["https://betwinner2.com"]


def _client(args: argparse.Namespace) -> BetwinnerClient:
    bases = [b for b in (os.environ.get("BW_BASE_URLS") or ",".join(DEFAULT_BASES)).split(",") if b]
    return BetwinnerClient(bases, max_rps=args.max_rps, proxy=os.environ.get("BW_PROXY_URL") or None)


def cmd_probe(args: argparse.Namespace) -> int:
    """Check reachability from this network: status, latency, size, match count."""
    c = _client(args)
    r = c.live_list()
    out = {"ok": r.ok, "status": r.status, "latency_ms": round(r.latency_ms), "bytes": r.size, "error": r.error}
    if r.ok and r.payload:
        vals = r.payload.get("Value") or []
        out["matches"] = len(vals)
        out["live"] = sum(1 for v in vals if "curso" in str((v.get("SC") or {}).get("SLS", "")).lower())
        if vals:
            g = c.game(int(vals[0]["I"]))
            out["detail"] = {"ok": g.ok, "status": g.status, "bytes": g.size, "latency_ms": round(g.latency_ms)}
    if getattr(args, "line", False):
        out["line_feed"] = _probe_line(c)
    print(json.dumps(out, indent=2))
    return 0 if r.ok else 2


def _probe_line(c: BetwinnerClient) -> dict:
    """Does the pre-match board exist, and how far ahead are Masters totals visible?"""
    r = c.line_list()
    res: dict = {"ok": r.ok, "status": r.status, "bytes": r.size, "error": r.error}
    if r.ok and r.payload:
        vals = r.payload.get("Value") or []
        now = time.time()
        masters = [v for v in vals if str(v.get("L", "")).startswith("Masters")]
        ahead = sorted(round(((v.get("S") or now) - now) / 60) for v in masters)
        with_total = sum(1 for v in masters if any(e.get("G") == 17 for e in (v.get("E") or []) + [x for b in (v.get("AE") or []) for x in (b.get("ME") or [])]))
        res.update(matches=len(vals), masters=len(masters), masters_with_total_ladder=with_total,
                   masters_minutes_to_start=ahead[:25])
    return res


STATE_FILES = ("masters.sqlite", "masters_book.json", "cand.sqlite", "st2.sqlite", "st3.sqlite", "st4.sqlite", "st5.sqlite", "st0.sqlite", "calibra.sqlite", "sombra.sqlite", "lab.sqlite", "tg_status.json", "session.json", "users.json")


def _publish_wide_chunk(chunk: Path, release: str = "wide", prefix: str = "wide") -> None:
    """Tar one finished chunk, upload it to the `wide` release, delete it. Chunks that fail stay on disk and are retried."""
    import shutil
    pending = sorted(p for p in chunk.parent.glob("chunk_*") if p.is_dir() and p <= chunk)
    for d in pending:
        tar = d.parent / f"{prefix}-{d.name[6:]}.tar"
        subprocess.run(["tar", "-cf", str(tar), "-C", str(d.parent), d.name], check=True)
        have = subprocess.run(["gh", "release", "view", release], capture_output=True).returncode == 0
        if not have:
            subprocess.run(["gh", "release", "create", release, "--title", f"{release} captures", "--notes",
                            "Raw all-sports captures: one tar per ~20 min chunk (tape/*.jsonl.zst, wide_summary.json on the last)."],
                           capture_output=True)
        up = subprocess.run(["gh", "release", "upload", release, str(tar), "--clobber"], capture_output=True, text=True)
        if up.returncode != 0:
            logging.getLogger("vectiq.wide").warning("upload failed for %s: %s", tar.name, up.stderr[-200:])
            return
        shutil.rmtree(d, ignore_errors=True)
        tar.unlink(missing_ok=True)


def _par_notifier(args: argparse.Namespace):
    """Telegram alert for each PAR opportunity; only during the first `--alert-minutes` of this run (the successor takes over after that),
    estimated EV >= PAR_MIN_EV (default 0.20) and at most PAR_MAX_HOUR (default 24) alerts per hour, best EV first-come."""
    from vectiq import par
    from vectiq.notify import telegram
    t_end = time.time() + args.alert_minutes * 60
    min_ev = float(os.environ.get("PAR_MIN_EV", "0.20")); cap = int(os.environ.get("PAR_MAX_HOUR", "24"))
    sent: list[float] = []; log = logging.getLogger("vectiq.par")

    def hook(gid, game, sport, bets, minutes):
        now = time.time()
        if now > t_end:
            return
        bets = [b for b in bets if b.get("ev") is None or b["ev"] >= min_ev]
        sent[:] = [x for x in sent if now - x < 3600]
        if not bets or len(sent) >= cap:
            return
        sent.append(now)
        mid = telegram.send_alert(par.format_alert(game, sport, bets, minutes), silent=False)
        log.info("par alert %s vs %s sets=%s msg=%s", game.get("O1"), game.get("O2"), [b["set"] for b in bets], mid)
    return hook


def cmd_wide(args: argparse.Namespace) -> int:
    """Raw capture of every sport on the board (no signals, no Telegram); publishes a chunk every ~20 min."""
    from vectiq.wide import WideCapture
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    from functools import partial
    from vectiq.wide import PAR_SPORTS, REAL_OFFSETS_MIN, REAL_SPORTS
    if args.real:
        hook = partial(_publish_wide_chunk, release="real", prefix="real") if args.publish else None
        w = WideCapture(_client(args), Path(args.out), sports=REAL_SPORTS, game_budget=args.game_budget, on_chunk=hook,
                        pre_offsets=REAL_OFFSETS_MIN, max_sched=args.max_sched, results_budget=8)
    elif args.par:
        on_par = _par_notifier(args) if args.alert_minutes > 0 else None
        hook = partial(_publish_wide_chunk, release="par", prefix="par") if args.publish else None
        w = WideCapture(_client(args), Path(args.out), sports=PAR_SPORTS, game_budget=args.game_budget, on_chunk=hook,
                        prematch_s=args.prematch_s, line_every_s=1e18, results_budget=8, on_par=on_par)
    else:
        hook = _publish_wide_chunk if args.publish else None
        w = WideCapture(_client(args), Path(args.out), game_budget=args.game_budget, on_chunk=hook)
    w.run(args.minutes, args.interval)
    print(json.dumps(w.summary(), indent=1, ensure_ascii=False))
    return 0


def cmd_rescue(args: argparse.Namespace) -> int:
    """Ask the detail endpoint for matches the live list never showed finishing: does it still know the final score?"""
    from vectiq.feed.schema import parse_game
    c = _client(args)
    ids = [int(x) for x in Path(args.ids).read_text().split() if x.strip()]
    out = []
    for gid in ids:
        r = c.game(gid)
        row: dict = {"id": gid, "ok": r.ok, "status": r.status, "bytes": r.size}
        try:
            if r.ok and r.payload and r.payload.get("Value"):
                st = parse_game(r.payload, r.fetched_ms).state
                row.update(sets=[list(x) for x in st.sets], won=list(st.sets_won), live=st.live, sls=st.status, bo=st.best_of)
            elif r.ok:
                row["empty"] = True
        except Exception as e:  # noqa: BLE001
            row["parse_error"] = str(e)[:80]
        out.append(row)
    Path(args.out).write_text(json.dumps(out))
    _release_upload([Path(args.out)])
    print(f"{sum(1 for o in out if o.get('sets') is not None)}/{len(out)} with state")
    return 0


def _release_upload(paths: list[Path]) -> None:
    subprocess.run(["gh", "release", "create", "ledger", "--title", "ledger", "--notes", "paper ledger",
                    "--latest=false"], check=False, capture_output=True)
    for p in paths:
        if p.exists():
            subprocess.run(["gh", "release", "upload", "ledger", str(p), "--clobber"], check=False)


def _handoff_in(col: Collector, out: Path) -> None:
    """Called when this run starts trading: take over the previous run's ledger and distribution book."""
    subprocess.run(["gh", "release", "download", "ledger", "--pattern", "masters.sqlite", "--pattern",
                    "masters_book.json", "--pattern", "cand.sqlite", "--pattern", "st2.sqlite", "--pattern", "st3.sqlite", "--pattern", "st4.sqlite", "--pattern", "st5.sqlite", "--pattern", "st0.sqlite", "--pattern", "calibra.sqlite", "--pattern", "sombra.sqlite", "--pattern", "lab.sqlite", "--pattern", "tg_status.json", "--pattern", "session.json", "--pattern", "users.json",
                    "--dir", str(out), "--clobber"],
                   check=False, capture_output=True)
    col.mledger.reopen()
    col.session.reload()                      # the balance the user typed in the previous run
    if col.cand is not None:
        col.cand.reopen()
    if col.st2 is not None:
        col.st2.reopen()
    if col.st3 is not None:
        col.st3.reopen()
    if col.st4 is not None:
        col.st4.reopen()
    if col.st5 is not None:
        col.st5.reopen()
    if col.st0 is not None:
        col.st0.reopen()
    if col.calibra is not None:
        col.calibra.reopen()
    if col.lab is not None:
        try:
            col.lab.reopen()
        except Exception:  # noqa: BLE001 - test layer
            logging.getLogger("vectiq.cli").warning("lab reopen failed", exc_info=True)
    if col.sombra is not None:
        try:
            col.sombra.takeover()                 # individual shadow: reload ratings + apply the finals seen while passive
        except Exception:  # noqa: BLE001 - shadow layer: never block the hand-over
            logging.getLogger("vectiq.cli").warning("sombra takeover failed", exc_info=True)
    loaded = MastersBook.load(out / "masters_book.json")
    for gid, (sets, _) in col.finals.items():  # finals this run saw before taking over
        loaded.add_match(gid, sets)
    col.book = loaded
    (out / "trading.flag").write_text("1")
    logging.getLogger("vectiq.cli").info("handoff in: bankroll=%.2f settled=%d", col.mledger.bankroll,
                                         len(col.mledger.settled_series()))


def _handoff_out(col: Collector, out: Path) -> None:
    """Called when this run stops trading: publish the state the next run takes over."""
    col.book.save(out / "masters_book.json")
    if col.sombra is not None:
        try:
            col.sombra.flush(force=True)
        except Exception:  # noqa: BLE001
            logging.getLogger("vectiq.cli").warning("sombra flush failed", exc_info=True)
    _release_upload([out / n for n in STATE_FILES])
    (out / "trading.flag").unlink(missing_ok=True)


def cmd_collect(args: argparse.Namespace) -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    out = Path(args.out)
    tape = TapeWriter(out / "tape")
    # retired 2026-11-04 (no evidence of an edge): the paper/Setka books, Manus' fixed rule and Devin's ST0/ST1 board
    ledger = shadow = cand = None
    st2_ledger = PaperLedger(out / "st2.sqlite", start_bankroll=1000.0)   # ST2-core shadow, flat ~$1 + observation log
    st3_ledger = PaperLedger(out / "st3.sqlite", start_bankroll=100.0)    # ST3: compounding 1 % of a $100 bankroll
    st4_ledger = PaperLedger(out / "st4.sqlite", start_bankroll=100.0)    # ST4: Under after a 2-0 blowout (second chance)
    st5_ledger = PaperLedger(out / "st5.sqlite", start_bankroll=100.0)    # ST5: Markov model, Under >= 65 %
    st0_ledger = PaperLedger(out / "st0.sqlite", start_bankroll=100.0)    # ST0: pre-match Under on the lowest rung
    mledger = PaperLedger(out / "masters.sqlite", start_bankroll=args.bankroll)
    calibra = Calibra(out / "calibra.sqlite")                              # CALIBRA: shadow learning layer
    sombra = None                                                          # ten mined rules, one by one, paper only, no alerts
    if os.environ.get("VECTIQ_SOMBRA", "1") != "0":
        try:
            sombra = Sombra(out / "sombra.sqlite")
        except Exception:  # noqa: BLE001 - a shadow layer must never stop the collector
            logging.getLogger("vectiq.cli").warning("sombra disabled (init failed)", exc_info=True)
    lab = None                                                             # owner-only test channel: own bot, own ledger
    if os.environ.get("VECTIQ_LAB", "1") != "0":
        try:
            lab = LabLive(out / "lab.sqlite")
        except Exception:  # noqa: BLE001 - a test layer must never stop the collector
            logging.getLogger("vectiq.cli").warning("lab disabled (init failed)", exc_info=True)
    book = MastersBook.load(out / "masters_book.json")
    t0 = time.time()
    chat = telegram.shadow_chat()
    col = Collector(
        _client(args), tape, ledger, shadow=shadow, mledger=mledger, book=book, cand=cand, st2_ledger=st2_ledger,
        st3_ledger=st3_ledger, st4_ledger=st4_ledger, st5_ledger=st5_ledger, st0_ledger=st0_ledger, calibra=calibra, sombra=sombra, lab=lab, session=Session(out / "session.json"), users=Users(out / "users.json"),
        channel_alerts=os.environ.get("VECTIQ_CHANNEL_ALERTS", "off") == "on", edit_msg=lambda ch, mid, t, b=None: telegram.edit_message(ch, mid, t, b),
        send_to=lambda cid, txt, b=None, silent=False: telegram.send_alert(txt, b, silent, chat_id=str(cid)), alerts=os.environ.get("VECTIQ_ALERTS", "st3,st5,st0,stc"),   # st3 | pre | masters (legacy) | any mix
        masters_live=os.environ.get("VECTIQ_MASTERS_LIVE", "off") == "on",
        notify_alert=lambda m, b=None, silent=False: telegram.send_alert(m, b, silent, chat_id=chat),
        arm=os.environ.get("VECTIQ_ARM", "on"),          # on | silent | off
        poll_updates=lambda off: telegram.get_updates(off), pin=telegram.pin_message,
        ack_callback=lambda cid, txt, ch, mid, lab: telegram.ack_callback(cid, txt, ch, mid, lab), alert_chat=chat,
        notify=lambda m: telegram.send(m, chat_id=chat), book_path=out / "masters_book.json",
        notify_doc=lambda path, cap: telegram.send_document(path, cap, chat_id=chat), dashboard_dir=out,
        notify_photo=lambda path, cap: telegram.send_photo(path, cap, chat_id=chat),
        notify_status=lambda text: telegram.upsert_status(text, out / "tg_status.json", chat_id=chat),
        shadow_state_dir=out / "devin_state",
        trade_from_s=t0 + args.trade_from_min * 60 if args.trade_from_min else None,
        trade_until_s=t0 + args.trade_until_min * 60 if args.trade_until_min else None,
        on_trade_start=(lambda c: _handoff_in(c, out)) if args.trade_from_min else None,
        on_trade_stop=lambda c: _handoff_out(c, out))
    if not args.trade_from_min:
        (out / "trading.flag").write_text("1")  # chained runs get the flag in _handoff_in
    col.run(args.minutes * 60, args.interval)
    col.book.save(out / "masters_book.json")
    print(json.dumps({"st3": st3_ledger.summary(), "st4": st4_ledger.summary(), "st5": st5_ledger.summary(), "st0": st0_ledger.summary(), "st2": st2_ledger.summary(), "masters": mledger.summary(), **({"sombra": sombra.summary()} if sombra is not None else {})}))
    return 0


def cmd_tables(args: argparse.Namespace) -> int:
    from vectiq.store import tables
    print(json.dumps(tables.build(Path(args.tape), Path(args.out))))
    return 0


def cmd_publish(args: argparse.Namespace) -> int:
    """Upload recently written shards as release assets (one tag per shard's UTC day).

    Shards touched in the last 3 h are uploaded regardless of today's date, so the last
    minutes before midnight are never stranded. Asset names carry the run id: a new
    runner can never overwrite what a previous runner already published.
    """
    import shutil
    import tempfile

    run = os.environ.get("GITHUB_RUN_ID", "local")
    created: set[str] = set()
    with tempfile.TemporaryDirectory() as tmp:
        for p in sorted(Path(args.tape).rglob("*.jsonl.zst")):
            if time.time() - p.stat().st_mtime > 3 * 3600:
                continue
            y, m, d = p.parent.parts[-3:]
            tag = f"tape-{y}-{m}-{d}"
            if tag not in created:
                subprocess.run(["gh", "release", "create", tag, "--title", tag, "--notes", "raw tape shards",
                                "--latest=false"], check=False, capture_output=True)
                created.add(tag)
            asset = Path(tmp) / f"{y}-{m}-{d}_{p.name[:2]}_r{run}.jsonl.zst"
            shutil.copyfile(p, asset)
            subprocess.run(["gh", "release", "upload", tag, str(asset), "--clobber"], check=False)
    base = Path(args.tape).parent
    if (base / "trading.flag").exists():  # only the run that currently owns the state may publish it
        _release_upload([base / n for n in STATE_FILES])
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="vectiq")
    sub = p.add_subparsers(dest="cmd", required=True)
    for name, fn in (("probe", cmd_probe), ("collect", cmd_collect)):
        sp = sub.add_parser(name)
        sp.add_argument("--max-rps", type=float, default=4.0)
        if name == "probe":
            sp.add_argument("--line", action="store_true", help="also test the pre-match board")
        if name == "collect":
            sp.add_argument("--minutes", type=float, default=345)
            sp.add_argument("--interval", type=float, default=3.0)
            sp.add_argument("--out", default="data")
            sp.add_argument("--bankroll", type=float, default=100.0)
            sp.add_argument("--trade-from-min", type=float, default=0.0,
                            help="chained runs wait this long (passive capture) before taking over trading")
            sp.add_argument("--trade-until-min", type=float, default=335.0)
        sp.set_defaults(fn=fn)
    wd = sub.add_parser("wide"); wd.add_argument("--minutes", type=float, default=30); wd.add_argument("--interval", type=float, default=10.0)
    wd.add_argument("--out", default="data/wide"); wd.add_argument("--max-rps", type=float, default=4.0)
    wd.add_argument("--game-budget", type=int, default=12); wd.add_argument("--publish", action="store_true"); wd.add_argument("--par", action="store_true"); wd.add_argument("--real", action="store_true"); wd.add_argument("--max-sched", type=int, default=30); wd.add_argument("--prematch-s", type=float, default=900.0); wd.add_argument("--alert-minutes", type=float, default=0.0); wd.set_defaults(fn=cmd_wide)
    rs = sub.add_parser("rescue"); rs.add_argument("--ids", default="tools/rescue_ids.txt"); rs.add_argument("--out", default="rescue.json")
    rs.add_argument("--max-rps", type=float, default=3.0); rs.set_defaults(fn=cmd_rescue)
    t = sub.add_parser("tables"); t.add_argument("--tape", default="data/tape"); t.add_argument("--out", default="data/tables"); t.set_defaults(fn=cmd_tables)
    u = sub.add_parser("publish"); u.add_argument("--tape", default="data/tape"); u.set_defaults(fn=cmd_publish)
    a = p.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    raise SystemExit(main())
