"""Thread-sicherer Zustand zwischen Steuerschleife und Web-Interface."""
from __future__ import annotations

import threading
import time


class SharedState:
    def __init__(self, run_minutes: float, long_press: float) -> None:
        self._lock = threading.Lock()
        self._virtual_until = 0.0
        self._long_press = long_press
        self._snap = {
            "ac1": False, "ac2": False, "ac4": False,
            "rel1": False, "rel4": False,
            "timer_remaining_s": 0.0,
            "timer_total_s": run_minutes * 60,
        }

    def snapshot(self) -> dict:
        with self._lock:
            return dict(self._snap)

    def update(self, **values) -> None:
        with self._lock:
            self._snap.update(values)

    def press_ac4(self, now: float | None = None) -> None:
        """Virtueller AC4-Tastendruck (lang genug für die Langdruck-Erkennung)."""
        now = time.monotonic() if now is None else now
        with self._lock:
            self._virtual_until = now + self._long_press + 0.5

    def virtual_ac4(self, now: float) -> bool:
        with self._lock:
            return now < self._virtual_until
