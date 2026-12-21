"""Dienst: liest GPIO-Eingänge, schaltet Relais."""
from __future__ import annotations

import argparse
import logging
import signal
import time
import tomllib
from pathlib import Path

from . import web
from .logic import Controller, Debouncer
from .state import SharedState

log = logging.getLogger("gardenwater")

DEFAULTS = {
    "pins": {"ac_in1": 12, "ac_in2": 16, "ac_in3": 20, "ac_in4": 21, "dc_in1": 24, "dc_in2": 25, "dc_in3": 8, "dc_in4": 7,
             "rel1_card1": 14, "rel2_card1": 15, "rel1_card2": 18, "rel2_card2": 23},
    "inputs": {"active_low": True, "dc_active_low": True, "debounce_s": 0.2, "long_press_s": 1.0},
    "relays": {"active_low": True},
    "timer": {"run_minutes": 30.0},
    "web": {"enabled": True, "host": "0.0.0.0", "port": 8080, "token": "", "test_timeout_s": 600},
    "poll_interval_s": 0.02,
}


DC_INPUTS = ("dc_in1", "dc_in2", "dc_in3", "dc_in4")
REMOVED_PINS = ("rel1", "rel4")  # alte Relais-Schlüssel (vor 0.3)
LEGACY_PINS = {"ac1": "ac_in1", "ac2": "ac_in2", "ac4": "ac_in4"}  # alte Schlüssel (vor 0.2)


def load_config(path: Path | None) -> dict:
    cfg = {k: (dict(v) if isinstance(v, dict) else v) for k, v in DEFAULTS.items()}
    if path:
        with open(path, "rb") as f:
            user = tomllib.load(f)
        pins = user.get("pins", {})
        for old, new in LEGACY_PINS.items():
            if old in pins:
                log.warning("Config [pins] %s ist veraltet, bitte in %s umbenennen", old, new)
                pins.setdefault(new, pins.pop(old))
        for old in REMOVED_PINS:
            if old in pins:
                # Die Relais wurden umbenannt UND neu belegt: alte Werte nicht übernehmen.
                log.warning("Config [pins] %s wird ignoriert (Relais heißen jetzt rel1_card1, "
                            "rel2_card1, rel1_card2, rel2_card2); bitte Config anpassen", old)
                del pins[old]
        for k, v in user.items():
            if isinstance(v, dict):
                cfg.setdefault(k, {}).update(v)
            else:
                cfg[k] = v
    used = {}
    for name, pin in cfg["pins"].items():
        if pin in used:
            raise ValueError(f"GPIO {pin} ist doppelt belegt: {used[pin]} und {name}")
        used[pin] = name
    return cfg


def run(cfg: dict) -> None:
    from gpiozero import DigitalInputDevice, DigitalOutputDevice  # nur auf dem Pi

    pins, inp, rel = cfg["pins"], cfg["inputs"], cfg["relays"]
    # pull_up=True: Eingang liegt im Ruhezustand auf 1; active_state=False -> "aktiv" = 0
    def make_in(pin, active_low):
        return DigitalInputDevice(pin, pull_up=active_low, bounce_time=None)

    ins = {n: make_in(pins[n], inp["active_low"]) for n in ("ac_in1", "ac_in2", "ac_in3", "ac_in4")}
    # ac_in3 und dc_in1..4: nur Anzeige auf der Testseite, nicht Teil der Logik
    ins.update({n: make_in(pins[n], inp["dc_active_low"]) for n in DC_INPUTS})
    outs = {
        n: DigitalOutputDevice(pins[n], active_high=not rel["active_low"], initial_value=False)
        for n in SharedState.RELAYS
    }
    deb = {n: Debouncer(inp["debounce_s"]) for n in ins}
    ctl = Controller(cfg["timer"]["run_minutes"] * 60, inp["long_press_s"])
    shared = SharedState(cfg["timer"]["run_minutes"], inp["long_press_s"],
                         cfg["web"]["test_timeout_s"])
    srv = None
    if cfg["web"]["enabled"]:
        w = cfg["web"]
        srv = web.start(shared, w["host"], w["port"], w["token"])

    stop = False

    def _stop(*_):
        nonlocal stop
        stop = True

    signal.signal(signal.SIGTERM, _stop)
    signal.signal(signal.SIGINT, _stop)

    last = None
    was_test = False
    try:
        while not stop:
            now = time.monotonic()
            raw = {n: bool(ins[n].is_active) for n in ins}
            s = {n: deb[n].update(raw[n], now) for n in ins}  # Entprellung läuft immer weiter (auch im Testmodus)
            test = shared.test_outputs(now)
            if test is None:
                if was_test:
                    ctl.reset()  # nach dem Testmodus sauber neu starten
                    was_test = False
                s["ac_in4"] = s["ac_in4"] or shared.virtual_ac_in4(now)  # Taster im Web-Interface
                o = ctl.update(now, s["ac_in1"], s["ac_in2"], s["ac_in4"])
                relays = dict.fromkeys(SharedState.RELAYS, False)  # nicht angeschlossene Relais bleiben aus
                relays["rel2_card2"], relays["rel1_card1"] = o.pump, o.lamp
            else:
                was_test = True
                # Testmodus: Logik umgangen; s bleibt der entprellte Zustand, raw wird zusätzlich gemeldet
                relays = test
            shared.update(**s, **{"raw_" + n: v for n, v in raw.items()}, **relays,
                          timer_remaining_s=round(ctl.timer_remaining(now), 1),
                          test_mode=test is not None,
                          test_remaining_s=round(shared.test_remaining(now), 1))
            for name, val in relays.items():
                outs[name].value = val
            state = (s["ac_in1"], s["ac_in2"], s["ac_in4"], relays["rel2_card2"], relays["rel1_card1"])
            if state != last:
                log.info("AC_IN1=%d AC_IN2=%d AC_IN4=%d -> Pumpe(Rel2_Card2)=%d Lampe(Rel1_Card1)=%d (Rest %.0fs)",
                         *map(int, state), ctl.timer_remaining(now))
                last = state
            time.sleep(cfg["poll_interval_s"])
    finally:
        if srv:
            srv.shutdown()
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
