# rpi-gardenwater-controller

Python-Dienst für den Raspberry Pi: liest drei Eingangssignale (AC_IN1, AC_IN2, AC_IN4; AC_IN3 ist nur zur Anzeige; dazu vier ungenutzte digitale Eingänge DC_IN1–4, ebenfalls nur auf der Testseite) und schaltet zwei Relais (Rel2_Card2 = Pumpe, Rel1_Card1 = Signallampe); zwei weitere Relais sind nicht angeschlossen und nur auf der Testseite sichtbar.

## Belegung (BCM)

| Name | Typ | GPIO |
|---|---|---|
| AC_IN1 | Eingang (Bewässerungsmodul 1 braucht Wasser) | 12 |
| AC_IN2 | Eingang (Bewässerungsmodul 2 braucht Wasser) | 16 |
| AC_IN3 | Eingang (nicht angeschlossen, nur auf der Testseite sichtbar) | 20 |
| AC_IN4 | Eingang (Taster: Pumpe manuell einschalten) | 21 |
| DC_IN1 | Digitaler Eingang (nicht verwendet, nur auf der Testseite) | 24 |
| DC_IN2 | Digitaler Eingang (nicht verwendet, nur auf der Testseite) | 25 |
| DC_IN3 | Digitaler Eingang (nicht verwendet, nur auf der Testseite) | 8 |
| DC_IN4 | Digitaler Eingang (nicht verwendet, nur auf der Testseite) | 7 |
| Rel1_Card1 | Relais (Signallampe, zeigt den Pumpenzustand) | 14 |
| Rel2_Card1 | Relais (nicht angeschlossen, nur auf der Testseite) | 15 |
| Rel1_Card2 | Relais (nicht angeschlossen, nur auf der Testseite) | 18 |
| Rel2_Card2 | Relais (Pumpe) | 23 |

> **Umbenennung / neue Belegung (0.3):** Die Relais hießen früher Rel1 (Pumpe, GPIO23) und Rel4 (Signallampe, GPIO15). Die Signallampe ist jetzt `Rel1_Card1` auf **GPIO14** (nicht mehr 15). Alte Config-Schlüssel `rel1`/`rel4` werden mit Warnung ignoriert, doppelt belegte GPIOs verhindern den Start.

## Logik

- Alle Eingänge werden mit 200 ms entprellt.
- AC_IN1/AC_IN2 werden aktiv, wenn das jeweilige Bewässerungsmodul Wasser braucht; dann soll die Pumpe laufen. Rel1_Card1 ist an, solange AC_IN1 oder AC_IN2 aktiv ist. Rel2_Card2 schaltet immer gemeinsam mit Rel1_Card1 (an und aus).
- AC_IN4 ist der Taster für das manuelle Einschalten der Pumpe: länger als 1 s aktiv (einmal pro Betätigung) startet einen Timer (Standard 30 min); währenddessen sind Rel2_Card2 und Rel1_Card1 an.
- Die Module haben Vorrang: Wird AC_IN1 oder AC_IN2 aktiv, während der manuelle Timer läuft, endet der Timer; danach bestimmen nur noch die Module die Pumpe.
- Solange AC_IN1 oder AC_IN2 aktiv ist, werden Aktivierungen über AC_IN4 ignoriert (auch nicht nachträglich, wenn AC_IN4 gehalten wird und AC_IN1/AC_IN2 danach abfallen).
- Ist AC_IN4 erneut länger als 1 s aktiv, während der Timer läuft (und AC_IN1/AC_IN2 inaktiv sind), wird der Timer abgebrochen (alles aus).
- Aus, wenn AC_IN1 und AC_IN2 inaktiv sind und der Timer abgelaufen ist.

## Web-Interface (PWA)

Läuft im selben Dienst (nur Standardbibliothek) auf `http://<pi>:8080`:

- zeigt auf der Übersicht den entprellten Zustand von AC_IN1, AC_IN2, AC_IN4, Rel2_Card2, Rel1_Card1 und die Timer-Restzeit (Aktualisierung jede Sekunde)
- Button „AC_IN4 auslösen“ wirkt wie ein langer AC_IN4-Druck, inkl. aller Regeln (wird bei aktivem AC_IN1/AC_IN2 ignoriert, bricht einen laufenden Timer ab)
- responsiv (Handy, Tablet, PC), Hell-/Dunkelmodus, installierbar als App (Manifest, Service Worker, Icons)
- **Testmodus** auf einem eigenen Bildschirm (`/test.html`, Link „Testmodus“ oben): umgeht die gesamte Steuerlogik. Rel2_Card2 (Pumpe) und Rel1_Card1 (Signallampe) lassen sich einzeln antippen und schalten; die nicht angeschlossenen Relais Rel2_Card1 und Rel1_Card2 sind dort ebenfalls sichtbar und schaltbar. AC_IN1, AC_IN2 und AC_IN4 werden live angezeigt, jeweils als **Rohzustand** (sofort) und **entprellt** (so sieht es die Logik); das hilft beim Prüfen der Verdrahtung und bei flackernden Signalen. Beim Starten und Beenden gehen beide Relais aus, ein laufender Timer wird verworfen, der AC_IN4-Button der Übersicht ist gesperrt, und dort erscheint ein Banner mit Link zum Testbildschirm. Der Testmodus endet nach `test_timeout_s` (Standard 10 min) ohne Bedienung automatisch; ein Neustart des Dienstes beendet ihn ebenfalls.
- JSON-API: `GET /api/state`, `POST /api/ac_in4`, `POST /api/test` (`{"enabled": true}`), `POST /api/relay` (`{"relay": "rel2_card2", "on": true}`)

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
