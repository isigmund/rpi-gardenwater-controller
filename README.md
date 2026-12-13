# rpi-gardenwater-controller

Python-Dienst für den Raspberry Pi: liest drei Eingangssignale (AC1, AC2, AC4) und schaltet zwei Relais (Rel1, Rel4).

## Belegung (BCM)

| Name | Typ | GPIO |
|---|---|---|
| AC1 | Eingang | 12 |
| AC2 | Eingang | 16 |
| AC4 | Eingang | 21 |
| Rel1 | Relais | 23 |
| Rel4 | Relais | 15 |

## Logik

- Alle Eingänge werden mit 200 ms entprellt.
- Rel4 ist an, solange AC1 oder AC2 aktiv ist. Rel1 schaltet immer gemeinsam mit Rel4 (an und aus).
- AC4 länger als 1 s aktiv (einmal pro Betätigung) startet einen Timer (Standard 30 min); währenddessen sind Rel1 und Rel4 an.
- Solange AC1 oder AC2 aktiv ist, werden Aktivierungen über AC4 ignoriert (auch nicht nachträglich, wenn AC4 gehalten wird und AC1/AC2 danach abfallen).
- Ist AC4 erneut länger als 1 s aktiv, während der Timer läuft (und AC1/AC2 inaktiv sind), wird der Timer abgebrochen (alles aus).
- Aus, wenn AC1 und AC2 inaktiv sind und der Timer abgelaufen ist.

## Installation (Pi)

```
sudo apt install python3-gpiozero
sudo cp config.example.toml /etc/gardenwater.toml   # Polarität prüfen!
sudo cp -r . /opt/rpi-gardenwater-controller
sudo cp systemd/gardenwater.service /etc/systemd/system/
sudo systemctl enable --now gardenwater
```

## Tests (ohne Pi)

```
python3 -m unittest discover -s tests -t .
```
