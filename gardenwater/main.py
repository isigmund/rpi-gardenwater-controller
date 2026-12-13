"""Dienst: liest GPIO-Eingänge, schaltet Relais."""
from __future__ import annotations

import argparse
import logging
import signal
import time
import tomllib
from pathlib import Path

from .logic import Controller, Debouncer

log = logging.getLogger("gardenwater")

DEFAULTS = {
    "pins": {"ac1": 12, "ac2": 16, "ac4": 21, "rel1": 23, "rel4": 15},
    "inputs": {"active_low": True, "debounce_s": 0.2, "long_press_s": 1.0},
    "relays": {"active_low": True},
    "timer": {"run_minutes": 30.0},
    "poll_interval_s": 0.02,
}


def load_config(path: Path | None) -> dict:
    cfg = {k: (dict(v) if isinstance(v, dict) else v) for k, v in DEFAULTS.items()}
    if path:
        with open(path, "rb") as f:
            user = tomllib.load(f)
        for k, v in user.items():
            if isinstance(v, dict):
                cfg.setdefault(k, {}).update(v)
            else:
                cfg[k] = v
    return cfg


def run(cfg: dict) -> None:
    from gpiozero import DigitalInputDevice, DigitalOutputDevice  # nur auf dem Pi

    pins, inp, rel = cfg["pins"], cfg["inputs"], cfg["relays"]
    # pull_up=True: Eingang liegt im Ruhezustand auf 1; active_state=False -> "aktiv" = 0
    def make_in(pin):
        return DigitalInputDevice(pin, pull_up=inp["active_low"], bounce_time=None)

    ins = {n: make_in(pins[n]) for n in ("ac1", "ac2", "ac4")}
    outs = {
        n: DigitalOutputDevice(pins[n], active_high=not rel["active_low"], initial_value=False)
        for n in ("rel1", "rel4")
    }
    deb = {n: Debouncer(inp["debounce_s"]) for n in ins}
    ctl = Controller(cfg["timer"]["run_minutes"] * 60, inp["long_press_s"])

    stop = False

    def _stop(*_):
        nonlocal stop
        stop = True

    signal.signal(signal.SIGTERM, _stop)
    signal.signal(signal.SIGINT, _stop)

    last = None
    try:
        while not stop:
            now = time.monotonic()
            s = {n: deb[n].update(bool(ins[n].is_active), now) for n in ins}
            o = ctl.update(now, s["ac1"], s["ac2"], s["ac4"])
            for name, val in (("rel1", o.rel1), ("rel4", o.rel4)):
                outs[name].value = val
            state = (s["ac1"], s["ac2"], s["ac4"], o.rel1, o.rel4)
            if state != last:
                log.info("AC1=%d AC2=%d AC4=%d -> Rel1=%d Rel4=%d (Rest %.0fs)",
                         *map(int, state), ctl.timer_remaining(now))
                last = state
            time.sleep(cfg["poll_interval_s"])
    finally:
        for d in outs.values():
            d.off()
            d.close()
        for d in ins.values():
            d.close()


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("-c", "--config", type=Path)
    args = p.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    run(load_config(args.config))


if __name__ == "__main__":
    main()
