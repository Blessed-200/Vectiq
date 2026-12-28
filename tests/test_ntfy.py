import threading
import time

from vectiq.notify.ntfy import NtfyNotifier


class Response:
    ok = True
    status_code = 200


class RecordingSession:
    def __init__(self):
        self.payloads = []
        self.called = threading.Event()

    def post(self, url, *, json, timeout):
        self.payloads.append((url, json, timeout))
        self.called.set()
        return Response()


def test_payload_is_plain_minimal_and_has_exact_copy_actions():
    payload = NtfyNotifier.payload(
        "private-topic",
        "ST3",
        "Jugador A vs Jugador B",
        105.5,
        2.2,
        live=True,
    )

    assert payload["topic"] == "private-topic"
    assert payload["title"] == "VECTIQ · ST3"
    assert payload["message"] == "EN VIVO\nJugador A vs Jugador B\nUNDER 105.5 · cuota 2.20"
    assert payload["priority"] == 4
    assert payload["actions"] == [
        {
            "action": "copy",
            "label": "COPIAR JUGADORES",
            "text": "Jugador A vs Jugador B",
        },
        {
            "action": "copy",
            "label": "COPIAR APUESTA",
            "text": "UNDER 105.5 · cuota 2.20",
        },
    ]
    assert "$" not in repr(payload)
    assert "bankroll" not in repr(payload).lower()
    assert "stake" not in repr(payload).lower()


def test_unconfigured_topic_disables_ntfy(monkeypatch):
    monkeypatch.delenv("NTFY_TOPIC", raising=False)
    session = RecordingSession()
    notifier = NtfyNotifier(session=session)

    assert not notifier.submit("st0:1", "ST0", "A vs B", 100, 2.1, live=False)
    assert notifier._thread is None
    assert not session.called.is_set()
    notifier.close()


def test_http_failure_is_isolated_and_duplicate_event_is_ignored():
    class FailedSession:
        def __init__(self):
            self.calls = 0

        def post(self, *_args, **_kwargs):
            self.calls += 1
            return type("FailedResponse", (), {"ok": False, "status_code": 503})()

    session = FailedSession()
    notifier = NtfyNotifier("topic", session=session)
    assert notifier.submit("st3:7:1", "ST3", "A vs B", 100, 2.2, live=True)
    assert not notifier.submit("st3:7:1", "ST3", "A vs B", 100, 2.2, live=True)
    notifier._queue.join()
    notifier.close()

    assert session.calls == 1


def test_submit_does_not_wait_for_slow_network_and_private_fanout_is_independent():
    entered = threading.Event()
    release = threading.Event()

    class SlowSession(RecordingSession):
        def post(self, url, *, json, timeout):
            entered.set()
            release.wait(timeout=2)
            return super().post(url, json=json, timeout=timeout)

    session = SlowSession()
    notifier = NtfyNotifier("topic", session=session)
    start = time.monotonic()
    assert notifier.submit("st0:42:1", "ST0", "A vs B", 100, 2.3, live=False)
    elapsed = time.monotonic() - start

    assert elapsed < 0.1
    assert entered.wait(timeout=1)
    release.set()
    notifier.close()
    assert len(session.payloads) == 1


def test_collector_ntfy_errors_do_not_change_telegram_delivery(tmp_path):
    from vectiq.collector import Collector
    from vectiq.store.tape import TapeWriter

    class BrokenNtfy:
        def submit(self, *_args, **_kwargs):
            raise RuntimeError("network unavailable")

        def close(self):
            pass

    telegram_sent = []
    collector = Collector(
        client=type("Client", (), {})(),
        tape=TapeWriter(tmp_path / "tape"),
        notify_alert=lambda text, *_args: telegram_sent.append(text) or 31,
        ntfy_notifier=BrokenNtfy(),
    )

    assert collector.notify_alert("alerta Telegram", None) == 31
    collector._ntfy_alert("st5:99:1", "ST5", "A vs B", 100, 2.1, live=True)

    assert telegram_sent == ["alerta Telegram"]
    collector.ntfy.close()


def test_ntfy_queue_is_not_fanned_out_per_telegram_user(tmp_path):
    from vectiq.collector import Collector
    from vectiq.store.tape import TapeWriter

    class Users:
        def active(self):
            return [(1, {}), (2, {})]

        def bank(self, _user, _dbs):
            return 100

        def stake(self, _user, bank, _now, pct, _mult):
            return bank * pct, False

        def record(self, *_args):
            pass

        def save(self):
            pass

    sent_to = []
    session = RecordingSession()
    notifier = NtfyNotifier("topic", session=session)
    collector = Collector(
        client=type("Client", (), {})(),
        tape=TapeWriter(tmp_path / "tape"),
        users=Users(),
        send_to=lambda uid, *_args: sent_to.append(uid) or uid,
        ntfy_notifier=notifier,
    )
    collector._ntfy_alert("st0:9:100:100", "ST0", "A vs B", 100, 2.0, live=False)
    collector._fan("st0", 9, 100, "A vs B", 0.01, lambda *_args: "Telegram alert")
    notifier._queue.join()
    notifier.close()

    assert sent_to == [1, 2]
    assert len(session.payloads) == 1


def test_collector_ntfy_only_accepts_operational_st0_st3_st5_stc(tmp_path):
    from vectiq.collector import Collector
    from vectiq.store.tape import TapeWriter

    session = RecordingSession()
    notifier = NtfyNotifier("topic", session=session)
    collector = Collector(
        client=type("Client", (), {})(),
        tape=TapeWriter(tmp_path / "tape"),
        ntfy_notifier=notifier,
    )

    collector._ntfy_alert("st0:1", "ST0", "A vs B", 100, 2.2, live=False)
    collector._ntfy_alert("st3:2", "ST3", "A vs B", 100, 2.2, live=True)
    collector._ntfy_alert("st5:3", "ST5", "A vs B", 100, 2.2, live=True)
    collector._ntfy_alert("stc:4", "STC · R1", "A vs B", 100, 2.2, live=True)
    collector._ntfy_alert("st4:4", "ST4", "A vs B", 100, 2.2, live=True)
    collector._ntfy_alert("pre:6", "PREPARTIDO", "A vs B", 100, 2.2, live=False)
    collector._ntfy_alert("masters:7", "MASTERS", "A vs B", 100, 2.2, live=True)
    notifier._queue.join()
    notifier.close()

    assert len(session.payloads) == 4
