# Goodix-27c6:5110-Fingerabdrucksensor unter Linux

[English](README.md) · **Deutsch**

Bringt den Fingerabdrucksensor des **Huawei MateBook 14 2021** unter Linux zum Laufen, inklusive KDE-Sperrbildschirm.

**Was es ist:** ein Patch für [libfprint](https://fprint.freedesktop.org/), die User-Space-Bibliothek hinter `fprintd`.
Es ist kein Kernel-Treiber, und es wird keine Firmware geflasht. Das offizielle libfprint unterstützt den Sensor nicht.
Es gab schon einen Community-Treiber, der auf dieser Sensor-Variante aber nicht lief. Dieser Patch behebt das. → [Technische Details](docs/TECHNICAL.de.md)

## Kompatibilität

Sensor prüfen mit `lsusb | grep 27c6`. Es muss **`27c6:5110`** angezeigt werden.

| Gerät | Status |
|---|---|
| MateBook 14 2021 (KLVL-WXX9) | ✅ getestet |
| MateBook D14 / D15 / D16, MateBook 14 AMD 2020 (laut Berichten `27c6:5110`) | ❓ ungetestet, sollte gehen |
| Andere Goodix-IDs | ❌ nicht unterstützt |

**Distros:** Der Installer funktioniert auf Arch und Arch-basierten Systemen (Manjaro, EndeavourOS, …). Auf anderen Distros muss man [selbst bauen](docs/TECHNICAL.de.md#manuell-bauen-andere-distros).
**Desktop:** KDE Plasma 6 ist getestet. GNOME sollte gehen, ist aber ungetestet.

## Installation

```bash
git clone https://github.com/anditv21/matebook-goodix-5110-fingerprint.git
cd matebook-goodix-5110-fingerprint
./install.sh --lang de
```

Danach im Startmenü **„Fingerabdruck“** öffnen, einen oder mehrere Finger auswählen und pro Finger 6× auflegen.
Unter **Finger verwalten** siehst du deine eingerichteten Finger und kannst einen neu scannen oder einzelne bzw. alle löschen.
Zum Entsperren den Finger auf den Sensor legen (beim MateBook 14 der Power-Knopf), während der Sperrbildschirm offen ist.

Wenn die Installation fehlschlägt, zeigt der Installer den fehlgeschlagenen Schritt und das Protokoll an (`~/.cache/goodix-fingerprint/`).

Zum Deinstallieren `./uninstall.sh` ausführen. Mit `--purge` werden auch die gespeicherten Fingerabdrücke gelöscht.

## Bekannte Probleme
- Die Erkennung ist weniger zuverlässig als unter Windows: etwa jede 20. Berührung braucht einen zweiten Versuch.

## Danksagung
- [libfprint](https://gitlab.freedesktop.org/libfprint/libfprint) und fprintd
- [goodix-fp-linux-dev/libfprint](https://github.com/goodix-fp-linux-dev/libfprint) – der ursprüngliche Goodix-TLS-Treiber und SIGFM-Abgleich (Alexander Meiler, Matthieu Charette, Natasha England-Elbro, Timur Mangliev)
- [goodix-fp-linux-dev/goodix-fp-dump](https://github.com/goodix-fp-linux-dev/goodix-fp-dump) – Protokoll-Analyse und Sensor-Werkzeuge
- [0x00002a/libfprint](https://github.com/0x00002a/libfprint) – Fork des Treibers
- [buxel/libfprint](https://github.com/buxel/libfprint) – GF511/5110-Unterstützung, auf der dieser Patch aufbaut; AUR-Paket `libfprint-goodixtls511-git` (Chris Na)

## Lizenz
LGPL-2.1-or-later
