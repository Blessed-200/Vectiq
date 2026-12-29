"""Bounded, asynchronous delivery of public sports alerts to ntfy."""
from __future__ import annotations

import logging
import os
import queue
import threading
from collections import deque

import requests

log = logging.getLogger("vectiq.notify.ntfy")


class NtfyNotifier:
    """Send one sanitized alert per event without blocking the collector."""

    def __init__(
        self,
        topic: str | None = None,
        *,
        session=requests,
        queue_size: int = 128,
        timeout: tuple[float, float] = (1.0, 2.0),
    ) -> None:
        self.topic = (os.environ.get("NTFY_TOPIC", "") if topic is None else topic).strip()
        self._session = session
        self._timeout = timeout
        self._queue: queue.Queue[dict | None] = queue.Queue(maxsize=queue_size)
        self._closing = threading.Event()
        self._seen: set[str] = set()
        self._seen_order: deque[str] = deque()
        self._thread: threading.Thread | None = None
        if self.topic:
            self._thread = threading.Thread(
                target=self._work, name="vectiq-ntfy", daemon=True
            )
            self._thread.start()

    @staticmethod
    def payload(
        topic: str,
        alert_type: str,
        players: str,
        line: float,
        odds: float | None,
        *,
        live: bool,
        side: str = "under",
        league: str | None = None,
        sets: list[tuple[int, int]] | None = None,
        status: str | None = None,
        event_time: str | None = None,
        url: str | None = None,
    ) -> dict:
        side_label = "UNDER" if side == "under" else "OVER"
        odds_text = f" · cuota {odds:.2f}" if odds is not None else ""
        names = players.strip()
        wager = f"{side_label} {line:g}{odds_text}"
        details = [
            "EN VIVO" if live else "PREPARTIDO",
            names,
        ]
        if league:
            details.append(f"Liga: {league}")
        details.append(wager)
        if sets:
            score = " · ".join(f"{home}-{away}" for home, away in sets)
            details.append(f"Sets: {score}")
        if status:
            details.append(f"Estado: {status}")
        if event_time:
            details.append(f"Hora del evento: {event_time}")
        if url:
            details.append(f"Betwinner: {url}")
        return {
            "topic": topic,
            "title": f"VECTIQ · {alert_type}",
            "message": "\n".join(details),
            "priority": 4,
            "actions": [
                {
                    "action": "copy",
                    "label": "COPIAR JUGADORES",
                    "value": names,
                },
            ],
        }

    def submit(
        self,
        event_id: str,
        alert_type: str,
        players: str,
        line: float,
        odds: float | None,
        *,
        live: bool,
        side: str = "under",
        league: str | None = None,
        sets: list[tuple[int, int]] | None = None,
        status: str | None = None,
        event_time: str | None = None,
        url: str | None = None,
    ) -> bool:
        """Queue a public sports alert; never wait for the network."""
        if not self.topic or self._closing.is_set():
            return False
        if event_id in self._seen:
            return False
        payload = self.payload(
            self.topic,
            alert_type,
            players,
            line,
            odds,
            live=live,
            side=side,
            league=league,
            sets=sets,
            status=status,
            event_time=event_time,
            url=url,
        )
        try:
            self._queue.put_nowait(payload)
        except queue.Full:
            log.warning("ntfy queue full; dropping alert type=%s", alert_type)
            return False
        self._seen.add(event_id)
        self._seen_order.append(event_id)
        if len(self._seen_order) > 4096:
            self._seen.discard(self._seen_order.popleft())
        return True

    def _work(self) -> None:
        while not self._closing.is_set() or not self._queue.empty():
            try:
                payload = self._queue.get(timeout=0.1)
            except queue.Empty:
                continue
            try:
                response = self._session.post(
                    "https://ntfy.sh", json=payload, timeout=self._timeout
                )
                if not response.ok:
                    log.warning(
                        "ntfy delivery failed: HTTP %s",
                        getattr(response, "status_code", "error"),
                    )
            except requests.RequestException as exc:
                log.warning("ntfy delivery failed: %s", type(exc).__name__)
            except Exception:
                log.exception("ntfy delivery failed")
            finally:
                self._queue.task_done()

    def close(self, timeout: float = 3.0) -> None:
        """Let the worker drain briefly on shutdown; never hold process exit indefinitely."""
        self._closing.set()
        if self._thread is not None:
            self._thread.join(timeout=max(0.0, timeout))
