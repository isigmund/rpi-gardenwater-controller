# CLAUDE.md

Raspberry-Pi-Dienst für Gartenwasser (Pins/Logik siehe README).
AC_IN1/AC_IN2 = Bewässerungsmodul 1/2 (aktiv = braucht Wasser, Pumpe soll laufen), AC_IN4 = Taster für manuelles Einschalten der Pumpe.
Rel1 schaltet die Pumpe, Rel4 die Signallampe, die den Pumpenzustand anzeigt (beide laufen in der Logik immer gemeinsam; nur im Testmodus einzeln). Sprache der Doku: Deutsch.

- Reine Logik in `gardenwater/logic.py` (ohne Hardware, getestet); GPIO nur in `gardenwater/main.py` (gpiozero, Import erst in `run`).
- Nur Standardbibliothek + gpiozero (auf dem Pi per apt). Python >= 3.11 (tomllib).
- Jede Logikänderung braucht einen Test in `tests/test_logic.py`.
- Tests: `python3 -m unittest discover -s tests -t .`
- Polarität: Ein- und Ausgänge sind active-low (vom Besitzer bestätigt), per Config änderbar.
- Web: `gardenwater/web.py` (http.server, Thread), `gardenwater/state.py` (geteilter Zustand, virtueller AC_IN4-Druck), PWA-Dateien in `gardenwater/static/` (kein Build). Bei Änderungen an statischen Dateien `CACHE` in `sw.js` hochzählen.
- `install.sh` (curl | sudo bash) installiert nach /opt, legt Benutzer `gardenwater` und die Unit aus `systemd/gardenwater.service` an. Der Ablauf steckt komplett in `main()` (Schutz vor abgeschnittenem Download); mit `shellcheck install.sh` prüfen. Unit und Skript müssen zusammenpassen (Benutzer, Pfade, WorkingDirectory beschreibbar wegen lgpio).
- Eingänge heißen AC_IN1/2/3/4 (früher AC1/AC2/AC4; alte Config-Schlüssel `ac1/ac2/ac4` werden mit Warnung weiter akzeptiert). AC_IN3 (GPIO20) ist nicht angeschlossen und fließt nicht in die Logik ein, erscheint nur auf der Testseite.
