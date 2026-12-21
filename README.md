# rpi-gardenwater-controller

Python-Dienst für den Raspberry Pi: liest drei Eingangssignale (AC_IN1, AC_IN2, AC_IN4; AC_IN3 ist nur zur Anzeige) und schaltet zwei Relais (Rel1, Rel4).

## Belegung (BCM)

| Name | Typ | GPIO |
|---|---|---|
| AC_IN1 | Eingang (Bewässerungsmodul 1 braucht Wasser) | 12 |
| AC_IN2 | Eingang (Bewässerungsmodul 2 braucht Wasser) | 16 |
| AC_IN3 | Eingang (nicht angeschlossen, nur auf der Testseite sichtbar) | 20 |
| AC_IN4 | Eingang (Taster: Pumpe manuell einschalten) | 21 |
| Rel1 | Relais (Pumpe) | 23 |
| Rel4 | Relais (Signallampe, zeigt den Pumpenzustand) | 15 |

## Logik

- Alle Eingänge werden mit 200 ms entprellt.
- AC_IN1/AC_IN2 werden aktiv, wenn das jeweilige Bewässerungsmodul Wasser braucht; dann soll die Pumpe laufen. Rel4 ist an, solange AC_IN1 oder AC_IN2 aktiv ist. Rel1 schaltet immer gemeinsam mit Rel4 (an und aus).
- AC_IN4 ist der Taster für das manuelle Einschalten der Pumpe: länger als 1 s aktiv (einmal pro Betätigung) startet einen Timer (Standard 30 min); währenddessen sind Rel1 und Rel4 an.
- Die Module haben Vorrang: Wird AC_IN1 oder AC_IN2 aktiv, während der manuelle Timer läuft, endet der Timer; danach bestimmen nur noch die Module die Pumpe.
- Solange AC_IN1 oder AC_IN2 aktiv ist, werden Aktivierungen über AC_IN4 ignoriert (auch nicht nachträglich, wenn AC_IN4 gehalten wird und AC_IN1/AC_IN2 danach abfallen).
- Ist AC_IN4 erneut länger als 1 s aktiv, während der Timer läuft (und AC_IN1/AC_IN2 inaktiv sind), wird der Timer abgebrochen (alles aus).
- Aus, wenn AC_IN1 und AC_IN2 inaktiv sind und der Timer abgelaufen ist.

## Web-Interface (PWA)

Läuft im selben Dienst (nur Standardbibliothek) auf `http://<pi>:8080`:

- zeigt auf der Übersicht den entprellten Zustand von AC_IN1, AC_IN2, AC_IN4, Rel1, Rel4 und die Timer-Restzeit (Aktualisierung jede Sekunde)
- Button „AC_IN4 auslösen“ wirkt wie ein langer AC_IN4-Druck, inkl. aller Regeln (wird bei aktivem AC_IN1/AC_IN2 ignoriert, bricht einen laufenden Timer ab)
- responsiv (Handy, Tablet, PC), Hell-/Dunkelmodus, installierbar als App (Manifest, Service Worker, Icons)
- **Testmodus** auf einem eigenen Bildschirm (`/test.html`, Link „Testmodus“ oben): umgeht die gesamte Steuerlogik. Rel1 (Pumpe) und Rel4 (Signallampe) lassen sich einzeln antippen und schalten. AC_IN1, AC_IN2 und AC_IN4 werden live angezeigt, jeweils als **Rohzustand** (sofort) und **entprellt** (so sieht es die Logik); das hilft beim Prüfen der Verdrahtung und bei flackernden Signalen. Beim Starten und Beenden gehen beide Relais aus, ein laufender Timer wird verworfen, der AC_IN4-Button der Übersicht ist gesperrt, und dort erscheint ein Banner mit Link zum Testbildschirm. Der Testmodus endet nach `test_timeout_s` (Standard 10 min) ohne Bedienung automatisch; ein Neustart des Dienstes beendet ihn ebenfalls.
- JSON-API: `GET /api/state`, `POST /api/ac_in4`, `POST /api/test` (`{"enabled": true}`), `POST /api/relay` (`{"relay": "rel1", "on": true}`)

**Sicherheit:** Ohne `token` kann jeder im Netz AC_IN4 auslösen. Nur im vertrauenswürdigen LAN betreiben oder in `[web]` ein `token` setzen. Installation als PWA auf dem Handy verlangt HTTPS (oder `localhost`); über reines `http://<pi>:8080` funktioniert das Web-Interface, aber der Browser bietet die Installation meist nicht an. Dafür einen Reverse-Proxy (z. B. Caddy) mit Zertifikat davorsetzen.

Icons neu erzeugen: `python3 tools/make_icons.py`.

## Installation (Pi)

Voraussetzung: Raspberry Pi OS Bookworm oder neuer (Python >= 3.11, systemd), Internetzugang.

```
curl -fsSL https://raw.githubusercontent.com/isigmund/rpi-gardenwater-controller/main/install.sh | sudo bash
```

Das Skript prüft zuerst die Voraussetzungen (root, Linux/Pi, systemd, apt, Python-Version, GitHub erreichbar, Port frei, GPIO-Gerät) und ändert nichts, wenn eine Prüfung fehlschlägt. Dann installiert es die Pakete (`python3-gpiozero`, GPIO-Backend `python3-lgpio`), legt den Systembenutzer `gardenwater` (Gruppe `gpio`) an, kopiert das Programm nach `/opt/rpi-gardenwater-controller`, legt `/etc/gardenwater.toml` an (nur wenn sie fehlt), installiert und aktiviert die systemd-Unit, prüft den GPIO-Zugriff und startet den Dienst. Erneutes Ausführen aktualisiert das Programm und behält die Config.

Optionen (nach `bash -s --`): `--check` (nur prüfen), `--no-start`, `--ref <Branch|Tag|Commit>`, `--source <Ordner>` (lokaler Checkout), `--uninstall` (behält Config und Benutzer), `--uninstall --purge` (entfernt alles).

```
curl -fsSL https://raw.githubusercontent.com/isigmund/rpi-gardenwater-controller/main/install.sh | sudo bash -s -- --check
```

Nach der Installation: Polarität und Verdrahtung im Web-Interface unter `/test.html` prüfen, bevor die Pumpe angeschlossen wird. Logs: `journalctl -u gardenwater -f`.

## Tests (ohne Pi)

```
python3 -m unittest discover -s tests -t .
```
