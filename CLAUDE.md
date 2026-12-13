# CLAUDE.md

Raspberry-Pi-Dienst für Gartenwasser (Pins/Logik siehe README). Sprache der Doku: Deutsch.

- Reine Logik in `gardenwater/logic.py` (ohne Hardware, getestet); GPIO nur in `gardenwater/main.py` (gpiozero, Import erst in `run`).
- Nur Standardbibliothek + gpiozero (auf dem Pi per apt). Python >= 3.11 (tomllib).
- Jede Logikänderung braucht einen Test in `tests/test_logic.py`.
- Tests: `python3 -m unittest discover -s tests -t .`
- Polarität (active_low) von Ein-/Ausgängen ist eine Annahme, per Config änderbar.
