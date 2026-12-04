"""Telegram delivery and message formatting (plain, dense, no emoji noise)."""
from __future__ import annotations

import html
import os
from datetime import datetime, timedelta, timezone

import requests

from vectiq.signals.engine import Signal


def shadow_chat() -> str | None:
    return os.environ.get("TELEGRAM_CHAT_ID_SHADOW") or os.environ.get("TELEGRAM_CHAT_ID")


def format_signal(s: Signal, mode: str = "PAPER") -> str:
    sets = "  ".join(f"{a}-{b}" for a, b in s.sets)
    side = "MÁS DE" if s.side == "over" else "MENOS DE"
    e = html.escape
    return (
        f"<b>VECTIQ</b> · {mode}\n"
        f"{e(s.players)}\n"
        f"<i>{e(s.league)}</i> · sets {e(sets)}\n"
        f"────────────────\n"
        f"<b>Total del partido  {side} {s.line:g}</b>\n"
        f"Cuota casa      {s.price:.3f}\n"
        f"Cuota justa     {s.fair_odds:.3f}   (P {s.p_model * 100:.1f} %)\n"
        f"Ventaja (EV)    {s.ev * 100:+.1f} %\n"
        f"Stake sugerido  {s.stake_frac * 100:.2f} % del banco\n"
        f"────────────────\n"
        f"<code>modelo {s.model_total:.1f} · mercado {s.market_median:.1f} · id {s.game_id}</code>"
    )


def send(text: str, token: str | None = None, chat_id: str | None = None) -> bool:
    token = token or os.environ.get("TELEGRAM_BOT_TOKEN")
    chat_id = chat_id or os.environ.get("TELEGRAM_CHAT_ID")
    if not token or not chat_id:
        return False
    r = requests.post(f"https://api.telegram.org/bot{token}/sendMessage", timeout=10,
                      json={"chat_id": chat_id, "text": text, "parse_mode": "HTML", "disable_web_page_preview": True})
    return r.ok


def send_document(path, caption: str = "", token: str | None = None, chat_id: str | None = None) -> bool:
    token = token or os.environ.get("TELEGRAM_BOT_TOKEN")
    chat_id = chat_id or os.environ.get("TELEGRAM_CHAT_ID")
    if not token or not chat_id:
        return False
    with open(path, "rb") as fh:
        r = requests.post(f"https://api.telegram.org/bot{token}/sendDocument", timeout=30,
                          data={"chat_id": chat_id, "caption": caption, "parse_mode": "HTML"}, files={"document": fh})
    return r.ok


def send_photo(path, caption: str = "", token: str | None = None, chat_id: str | None = None) -> bool:
    token = token or os.environ.get("TELEGRAM_BOT_TOKEN")
    chat_id = chat_id or os.environ.get("TELEGRAM_CHAT_ID")
    if not token or not chat_id:
        return False
    with open(path, "rb") as fh:
        r = requests.post(f"https://api.telegram.org/bot{token}/sendPhoto", timeout=30,
                          data={"chat_id": chat_id, "caption": caption, "parse_mode": "HTML"}, files={"photo": fh})
    return r.ok


def upsert_status(text: str, state_file, token: str | None = None, chat_id: str | None = None) -> bool:
    """One pinned message that is edited in place (no chat spam). Message id lives in ``state_file`` (handed over
    between runs); if the old message is gone a new one is sent and pinned."""
    import json
    from pathlib import Path
    token = token or os.environ.get("TELEGRAM_BOT_TOKEN")
    chat_id = chat_id or os.environ.get("TELEGRAM_CHAT_ID")
    if not token or not chat_id:
        return False
    sf = Path(state_file)
    mid = None
    if sf.exists():
        try:
            mid = json.loads(sf.read_text()).get("message_id")
        except ValueError:
            mid = None
    base = f"https://api.telegram.org/bot{token}"
    if mid:
        r = requests.post(f"{base}/editMessageText", timeout=10, json={
            "chat_id": chat_id, "message_id": mid, "text": text, "parse_mode": "HTML"})
        if r.ok or "not modified" in r.text:
            return True
    r = requests.post(f"{base}/sendMessage", timeout=10, json={"chat_id": chat_id, "text": text, "parse_mode": "HTML"})
    if not r.ok:
        return False
    mid = r.json()["result"]["message_id"]
    sf.write_text(json.dumps({"message_id": mid}))
    requests.post(f"{base}/pinChatMessage", timeout=10, json={"chat_id": chat_id, "message_id": mid,
                                                              "disable_notification": True})
    return True


def format_masters(pick, bankroll: float, *, mode: str = "PRUEBA", sprt: str = "on", drawdown: float = 0.0) -> str:
    """Short alert for the Masters UNDER engine (``pick`` is ``signals.masters.Pick``). Decision first, detail last."""
    e = html.escape
    sg = pick.signal
    when = f"prepartido, empieza en {pick.minutes_to_start:.0f} min" if pick.minutes_to_start is not None else \
        f"EN VIVO, {pick.stage} ({'  '.join(f'{a}-{b}' for a, b in sg.sets)})"
    alt = " · ".join(f"{ln:g}@{o:.2f}" for ln, o, _, _ in pick.alts[:2])
    return "\n".join([
        f"<b>MASTERS UNDER</b> · {e(mode)}",
        f"<b>MENOS DE {sg.line:g}  @ {sg.price:.2f}</b>   (mínima {pick.min_odds:.2f})",
        e(sg.players) + " · " + e(sg.league),
        when,
        f"Apostar ≈ ${bankroll * sg.stake_frac:,.2f} ({sg.stake_frac * 100:.1f} %) · EV {sg.ev * 100:+.1f} %",
        f'<a href="{e(pick.url)}">Abrir en Betwinner</a>',
        f"<code>P {sg.p_model * 100:.1f} % · mercado {pick.p_market * 100:.1f} % · alt {alt or '-'} · "
        f"caída {drawdown * 100:.1f} % · {sprt.upper()} · id {sg.game_id}</code>",
    ])


def format_report(title: str, summ: dict, sprt: str, drawdown: float) -> str:
    return (f"<b>VECTIQ · {html.escape(title)}</b>\n"
            f"Apuestas liquidadas {summ['settled']} · P&L {summ['pnl']:+.2f} · ROI {summ['roi'] * 100:+.1f} %\n"
            f"CLV {summ['clv'] * 100:+.2f} % · banco {summ['bankroll']:.2f} · caída {drawdown * 100:.1f} %\n"
            f"Ventaja (SPRT): <b>{sprt.upper()}</b>")


# --------------------------------------------------------------------------- ST3 alerts (Cuba time, 12 h, buttons)
def _cuba_dt(ts_s: float) -> datetime:
    """Cuba wall clock as a fixed UTC offset (default -4, what Cuban phones show now).

    tzdata is NOT used on purpose: its Havana rules disagree with what Cuba actually applies this autumn, and a slim
    runner may not have it. If Cuba changes its clock again, set VECTIQ_CUBA_UTC (hours, e.g. -5) without a code change.
    """
    try:
        off = float(os.environ.get("VECTIQ_CUBA_UTC", "-4"))
    except ValueError:
        off = -4.0
    return datetime.fromtimestamp(ts_s, timezone(timedelta(hours=off)))


def cuba_clock(ts_s: float) -> str:
    """Wall clock in Cuba, 12-hour style (``8:20 PM``)."""
    d = _cuba_dt(ts_s)
    return f"{d.hour % 12 or 12}:{d.minute:02d} {'AM' if d.hour < 12 else 'PM'}"


def cuba_day(ts_s: float) -> str:
    return _cuba_dt(ts_s).strftime("%d/%m")


def exec_buttons(game_id: int) -> list[list[tuple[str, str]]]:
    return [[("Aceptada", f"x:{game_id}:ok"), ("Cuota menor", f"x:{game_id}:low")],
            [("No llegué / rechazada", f"x:{game_id}:no")]]


def _liga(league: str) -> str:
    """'Masters. Rusia. Mujeres' -> 'Rusia · Mujeres' (what the user scans for on Betwinner's live list)."""
    parts = [x.strip() for x in league.split(". ") if x.strip()]
    if parts and parts[0].lower().startswith("masters"):
        parts = parts[1:] or parts
    return " · ".join(parts)


def _names(players: str) -> str:
    """Each player in its own monospace span: one tap copies that name to the clipboard (Telegram behaviour)."""
    e = html.escape
    two = [x.strip() for x in players.split(" vs ")]
    if len(two) == 2:
        return f"<code>{e(two[0])}</code> vs <code>{e(two[1])}</code>"
    return f"<code>{e(players)}</code>"


_SEP = "──────"


def _tail(lines: list[str], note: str, url: str) -> str:
    e = html.escape
    if note:
        lines.append(e(note))
    lines.append(f'<a href="{e(url)}">Abrir partido en Betwinner</a>')
    return "\n".join(lines)


def format_st3(al, bankroll: float, stake_frac: float, url: str, *, note: str = "") -> str:
    """Live bet alert. The first four lines are what the iPhone lock screen shows: type, players, bet, stake."""
    a, b = al.set1
    return _tail([
        f"🔴 <b>EN VIVO</b> · {html.escape(_liga(al.league))}",
        _names(al.players),
        f"<b>MENOS DE {al.line:g} @ {al.price:.2f}</b> (mín {2.00:.2f})",
        f"💵 <b>${bankroll * stake_frac:,.2f}</b> · {stake_frac * 100:.1f} %",
        _SEP,
        f"Set 1: {a}-{b} · {cuba_clock(al.ts_ms / 1000)} Cuba",
    ], note, url)


def format_st4(al, bankroll: float, stake_frac: float, url: str, *, note: str = "") -> str:
    """Second-chance alert (after two sets won by the same player). Same four-line head as ST3."""
    sets = " · ".join(f"{a}-{b}" for a, b in al.sets)
    return _tail([
        f"🟠 <b>EN VIVO · SEGUNDA</b> · {html.escape(_liga(al.league))}",
        _names(al.players),
        f"<b>MENOS DE {al.line:g} @ {al.price:.2f}</b> (mín {2.00:.2f})",
        f"💵 <b>${bankroll * stake_frac:,.2f}</b> · {stake_frac * 100:.1f} %",
        _SEP,
        f"Sets: {sets} · {cuba_clock(al.ts_ms / 1000)} Cuba",
    ], note, url)


def format_st5(al, bankroll: float, stake_frac: float, url: str, *, note: str = "") -> str:
    """High-probability alert (Markov model). Same four-line head."""
    sets = " · ".join(f"{a}-{b}" for a, b in al.sets)
    return _tail([
        f"🟢 <b>EN VIVO · ALTA PROB.</b> · {html.escape(_liga(al.league))}",
        _names(al.players),
        f"<b>MENOS DE {al.line:g} @ {al.price:.2f}</b> (mín {al.min_price:.2f})",
        f"💵 <b>${bankroll * stake_frac:,.2f}</b> · {stake_frac * 100:.1f} %",
        _SEP,
        f"Modelo: {al.p * 100:.0f} % · Sets: {sets} · {cuba_clock(al.ts_ms / 1000)} Cuba",
    ], note, url)


def format_st0(al, bankroll: float, stake_frac: float, url: str, *, note: str = "") -> str:
    """Pre-match Under alert (ST0). Same four-line head as the live alerts."""
    left = f"en {max(0.0, (al.start_s - al.ts_ms / 1000.0) / 60.0):.0f} min" if al.start_s else "ya"
    return _tail([
        f"🟣 <b>PREPARTIDO</b> · {left} · {html.escape(_liga(al.league))}",
        _names(al.players),
        f"<b>MENOS DE {al.line:g} @ {al.price:.2f}</b> (mín {al.min_price:.2f})",
        f"💵 <b>${bankroll * stake_frac:,.2f}</b> · {stake_frac * 100:.1f} %",
        _SEP,
        f"Empieza {cuba_clock(al.start_s)} Cuba" if al.start_s else f"{cuba_clock(al.ts_ms / 1000)} Cuba",
    ], note, url)


def format_stc(al: dict, bankroll: float, stake_frac: float, url: str, *, note: str = "") -> str:
    """Conjunta alert: a shadow rule backed by at least one more strategy on the same match and side."""
    word = "MENOS" if al["side"] == "under" else "MÁS"
    return _tail([
        f"🟤 <b>CONJUNTA · {html.escape(al['rule'])}</b> · {html.escape(_liga(al['league']))}",
        _names(al["players"]),
        f"<b>{word} DE {al['line']:g} @ {al['price']:.2f}</b> (mín {al['min_price']:.2f})",
        f"💵 <b>${bankroll * stake_frac:,.2f}</b> · {stake_frac * 100:.1f} %",
        _SEP,
        f"Coinciden ({al['c']}): {' + '.join(al['names'])} · {cuba_clock(al['ts_ms'] / 1000)} Cuba",
    ], note, url)


def format_pre(pick, bankroll: float, stake_frac: float, start_s: float, *, note: str = "") -> str:
    """Pre-match bet alert, same four-line head."""
    sg = pick.signal
    return _tail([
        f"🔵 <b>PREPARTIDO</b> · en {pick.minutes_to_start or 0:.0f} min · {html.escape(_liga(sg.league))}",
        _names(sg.players),
        f"<b>MENOS DE {sg.line:g} @ {sg.price:.2f}</b> (mín {pick.min_odds:.2f})",
        f"💵 <b>${bankroll * stake_frac:,.2f}</b> · {stake_frac * 100:.1f} %",
        _SEP,
        f"Empieza {cuba_clock(start_s)} Cuba",
    ], note, pick.url)


def format_st3_arm(players: str, league: str, score: tuple[int, int], url: str, ts_s: float) -> str:
    return _tail([
        f"🟡 <b>PREPÁRATE</b> · {html.escape(_liga(league))}",
        f"{_names(players)} · set 1 va {score[0]}-{score[1]}",
        "Si cierra con ventaja de 5 o más, llega la apuesta.",
    ], "", url)


def send_alert(text: str, buttons: list[list[tuple[str, str]]] | None = None, silent: bool = False,
               token: str | None = None, chat_id: str | None = None) -> int | None:
    """Like ``send`` but returns the message id and can attach inline buttons ``[[(label, callback_data), ...], ...]``."""
    token = token or os.environ.get("TELEGRAM_BOT_TOKEN")
    chat_id = chat_id or os.environ.get("TELEGRAM_CHAT_ID")
    if not token or not chat_id:
        return None
    body: dict = {"chat_id": chat_id, "text": text, "parse_mode": "HTML", "disable_web_page_preview": True,
                  "disable_notification": silent}
    if buttons:
        body["reply_markup"] = {"inline_keyboard": [[{"text": t, "callback_data": d} for t, d in row] for row in buttons]}
    r = requests.post(f"https://api.telegram.org/bot{token}/sendMessage", timeout=10, json=body)
    return r.json()["result"]["message_id"] if r.ok else None


def pin_message(message_id: int, token: str | None = None, chat_id: str | None = None) -> None:
    """Pin a message in the channel (needs the bot to be admin with that right; best-effort, silent)."""
    token = token or os.environ.get("TELEGRAM_BOT_TOKEN")
    chat_id = chat_id or os.environ.get("TELEGRAM_CHAT_ID")
    if not token or not chat_id or not message_id:
        return
    try:
        requests.post(f"https://api.telegram.org/bot{token}/pinChatMessage", timeout=10,
                      json={"chat_id": chat_id, "message_id": message_id, "disable_notification": True})
    except Exception:  # noqa: BLE001
        pass


def get_updates(offset: int | None = None, token: str | None = None) -> list[dict]:
    token = token or os.environ.get("TELEGRAM_BOT_TOKEN")
    if not token:
        return []
    params: dict = {"timeout": 0, "allowed_updates": '["callback_query","message","channel_post"]'}
    if offset is not None:
        params["offset"] = offset
    try:
        r = requests.get(f"https://api.telegram.org/bot{token}/getUpdates", params=params, timeout=10)
        return r.json().get("result", []) if r.ok else []
    except Exception:  # noqa: BLE001 - polling is best-effort
        return []


def ack_callback(callback_id: str, text: str, chat_id: str | None = None, message_id: int | None = None,
                 label: str | None = None, token: str | None = None) -> None:
    """Toast the user and replace the buttons with one line saying what was recorded."""
    token = token or os.environ.get("TELEGRAM_BOT_TOKEN")
    if not token:
        return
    base = f"https://api.telegram.org/bot{token}"
    try:
        requests.post(f"{base}/answerCallbackQuery", timeout=10, json={"callback_query_id": callback_id, "text": text})
        if chat_id and message_id and label:
            requests.post(f"{base}/editMessageReplyMarkup", timeout=10, json={
                "chat_id": chat_id, "message_id": message_id,
                "reply_markup": {"inline_keyboard": [[{"text": label, "callback_data": "noop"}]]}})
    except Exception:  # noqa: BLE001
        pass


def edit_message(chat_id: str, message_id: int, text: str, buttons=None, token: str | None = None) -> bool:
    """Replace the text (and buttons) of a message we sent; a 'not modified' answer counts as success."""
    token = token or os.environ.get("TELEGRAM_BOT_TOKEN")
    if not token or not chat_id or not message_id:
        return False
    body: dict = {"chat_id": chat_id, "message_id": message_id, "text": text, "parse_mode": "HTML", "disable_web_page_preview": True}
    if buttons:
        body["reply_markup"] = {"inline_keyboard": [[{"text": t, "callback_data": d} for t, d in row] for row in buttons]}
    try:
        r = requests.post(f"https://api.telegram.org/bot{token}/editMessageText", timeout=10, json=body)
        return r.ok or "not modified" in r.text
    except Exception:  # noqa: BLE001
        return False
