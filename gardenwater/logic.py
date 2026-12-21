"""Reine Steuerlogik ohne Hardwarezugriff (einfach testbar)."""
from __future__ import annotations

from dataclasses import dataclass


class Debouncer:
    """Übernimmt einen neuen Wert erst, wenn er `delay` Sekunden stabil anliegt."""

    def __init__(self, delay: float, initial: bool = False) -> None:
        self.delay = delay
        self.value = initial
        self._candidate = initial
        self._since = 0.0

    def update(self, raw: bool, now: float) -> bool:
        if raw != self._candidate:
            self._candidate = raw
            self._since = now
        if self._candidate != self.value and now - self._since >= self.delay:
            self.value = self._candidate
        return self.value


@dataclass
class Outputs:
    pump: bool   # Rel2_Card2
    lamp: bool   # Rel1_Card1 (Signallampe)


class Controller:
    """Zustandsautomat.

    Regeln:
    - Lampe (Rel1_Card1) und Pumpe (Rel2_Card2) sind immer gemeinsam an, solange AC_IN1 oder AC_IN2
      aktiv ist oder der Timer läuft.
    - AC_IN4 länger als `long_press` Sekunden aktiv (einmal pro Betätigung):
        * AC_IN1 oder AC_IN2 aktiv       -> ignoriert
        * Timer läuft nicht        -> Timer starten (`run_time` Sekunden)
        * Timer läuft              -> Timer abbrechen (alles aus)
    - Wird AC_IN1 oder AC_IN2 aktiv, während der Timer läuft, endet der Timer (Module haben
      Vorrang); danach bestimmen allein AC_IN1/AC_IN2 die Pumpe.
    - Aus, wenn AC_IN1 und AC_IN2 inaktiv sind und der Timer abgelaufen ist.
    """

    def __init__(self, run_time: float = 1800.0, long_press: float = 1.0) -> None:
        self.run_time = run_time
        self.long_press = long_press
        self._timer_end: float | None = None
        self._ac_in4_since: float | None = None
        self._ac_in4_fired = False

    def reset(self) -> None:
        """Zustand verwerfen (nach dem Testmodus)."""
        self._timer_end = None
        self._ac_in4_since = None
        self._ac_in4_fired = False

    def timer_remaining(self, now: float) -> float:
        if self._timer_end is None:
            return 0.0
        return max(0.0, self._timer_end - now)

    def update(self, now: float, ac_in1: bool, ac_in2: bool, ac_in4: bool) -> Outputs:
        if self._timer_end is not None and now >= self._timer_end:
            self._timer_end = None

        if (ac_in1 or ac_in2) and self._timer_end is not None:
            self._timer_end = None  # Module haben Vorrang vor dem manuellen Timer

        if not ac_in4:
            self._ac_in4_since = None
            self._ac_in4_fired = False
        else:
            if self._ac_in4_since is None:
                self._ac_in4_since = now
            if not self._ac_in4_fired and now - self._ac_in4_since >= self.long_press:
                self._ac_in4_fired = True  # Betätigung ist verbraucht, auch wenn ignoriert
                if ac_in1 or ac_in2:
                    pass  # AC_IN1/AC_IN2 aktiv: AC_IN4 wird ignoriert
                elif self._timer_end is not None:
                    self._timer_end = None
                else:
                    self._timer_end = now + self.run_time

        run = ac_in1 or ac_in2 or self._timer_end is not None
        return Outputs(pump=run, lamp=run)
