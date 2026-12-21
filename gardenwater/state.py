"""Thread-sicherer Zustand zwischen Steuerschleife und Web-Interface."""
from __future__ import annotations

import threading
import time


class SharedState:
    RELAYS = ("rel1_card1", "rel2_card1", "rel1_card2", "rel2_card2")

    def __init__(self, run_minutes: float, long_press: float, test_timeout_s: float = 600.0) -> None:
        self._lock = threading.Lock()
        self._virtual_until = 0.0
        self._test_timeout = test_timeout_s
        self._test_until: float | None = None  # None = Testmodus aus
        self._manual = dict.fromkeys(self.RELAYS, False)
        self._long_press = long_press
        self._snap = {
            "ac_in1": False, "ac_in2": False, "ac_in3": False, "ac_in4": False,  # entprellt (so sieht es die Logik)
            "dc_in1": False, "dc_in2": False, "dc_in3": False, "dc_in4": False,
            "raw_ac_in1": False, "raw_ac_in2": False, "raw_ac_in3": False, "raw_ac_in4": False,  # unentprellt (Rohzustand)
            "raw_dc_in1": False, "raw_dc_in2": False, "raw_dc_in3": False, "raw_dc_in4": False,
            **dict.fromkeys(self.RELAYS, False),
            "timer_remaining_s": 0.0,
            "timer_total_s": run_minutes * 60,
            "test_mode": False,
            "test_remaining_s": 0.0,
        }

    def snapshot(self) -> dict:
        with self._lock:
            return dict(self._snap)

    # --- Testmodus: Steuerlogik umgehen, Relais einzeln schalten ---
    # Läuft nach `test_timeout_s` ohne Bedienung automatisch ab (Sicherheit:
    # vergessene Relais dürfen nicht dauerhaft an bleiben).

    def set_test_mode(self, enabled: bool, now: float | None = None) -> None:
        now = time.monotonic() if now is None else now
        with self._lock:
            self._manual = dict.fromkeys(self.RELAYS, False)  # Ein-/Austritt: Relais aus
            self._virtual_until = 0.0
            self._test_until = now + self._test_timeout if enabled else None

    def set_relay(self, name: str, on: bool, now: float | None = None) -> bool:
        """False, wenn der Testmodus nicht aktiv ist."""
        now = time.monotonic() if now is None else now
        with self._lock:
            if self._test_until is None or now >= self._test_until:
                return False
            self._manual[name] = on
            self._test_until = now + self._test_timeout
            return True

    def test_outputs(self, now: float) -> dict[str, bool] | None:
        """Relaiszustände {name: bool} im Testmodus, sonst None. Beendet abgelaufenen Testmodus."""
        with self._lock:
            if self._test_until is None:
                return None
            if now >= self._test_until:
                self._test_until = None
                self._manual = dict.fromkeys(self.RELAYS, False)
                return None
            return dict(self._manual)

    def test_remaining(self, now: float) -> float:
        with self._lock:
            return 0.0 if self._test_until is None else max(0.0, self._test_until - now)

    def update(self, **values) -> None:
        with self._lock:
            self._snap.update(values)

    def press_ac_in4(self, now: float | None = None) -> bool:
        """Virtueller AC_IN4-Tastendruck (lang genug für die Langdruck-Erkennung). False im Testmodus."""
        now = time.monotonic() if now is None else now
        with self._lock:
            if self._test_until is not None:
                return False
            self._virtual_until = now + self._long_press + 0.5
            return True

    def virtual_ac_in4(self, now: float) -> bool:
        with self._lock:
            return now < self._virtual_until
