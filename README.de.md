# Goodix-27c6:5110-Fingerabdrucksensor unter Linux

[English](README.md) · **Deutsch**

Bringt den Fingerabdrucksensor des **Huawei MateBook 14 2021** unter Linux zum Laufen, inklusive KDE-Sperrbildschirm und KWallet-Entsperrung.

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

## KWallet

KWallet berechnet seinen Schlüssel normalerweise aus dem Anmelde-Passwort. Bei
einer Fingerabdruck-Anmeldung ist dieses Passwort nicht verfügbar, deshalb bleibt
das Wallet danach gesperrt. Der Installer richtet dafür einen kleinen
PAM-Sitzungs-Hook ein. Öffne **Fingerabdruck → KWallet mit Fingerabdruck
entsperren** und gib einmal dein Wallet-Passwort ein (meist das Anmelde-Passwort).

Die App berechnet daraus den Wallet-Schlüssel, prüft ihn an einer Kopie des
Wallets und speichert nur den Schlüssel – TPM-geschützt mit `systemd-creds`. Das
Passwort selbst wird nicht gespeichert. Bei der nächsten Anmeldung startet der
Hook `ksecretd` mit diesem Schlüssel, sodass das Wallet bereits entsperrt ist.
Nach einer Änderung des Wallet-/Anmelde-Passworts die Einrichtung erneut ausführen.

Unterstützt wird das klassische Blowfish-Wallet `kdewallet` unter KDE Plasma 6 mit
SDDM. GPG-verschlüsselte Wallets werden nicht unterstützt. Fehlt der KWallet-Eintrag
in der App, ist KWallet nicht installiert.

## Dual-Boot mit Windows

Ist Windows parallel zu Linux installiert, kann es beim nächsten Windows-Boot
heimlich den internen TLS-Schlüssel (PSK) des Sensors ändern. Linux kann den
Sensor danach nicht mehr ansprechen: Einlesen/Entsperren schlägt mit
`enroll-unknown-error` oder einem TLS-/Cipher-Fehler im Log fehl, und der
Sensor reagiert auf nichts mehr (auch nicht auf einen USB-Reset oder
Suspend/Resume) – bis zum nächsten Neustart.

Das lässt sich reparieren, ohne irgendwas neu zu installieren – siehe
[`tools/dual-boot-psk-reset/`](tools/dual-boot-psk-reset/) für Diagnose-Script
und Fix.

## Bekannte Probleme
- Die Erkennung ist weniger zuverlässig als unter Windows: etwa jede 20. Berührung braucht einen zweiten Versuch.
- Windows im Dual-Boot kann den Sensor unter Linux kaputt machen, bis der Fix oben erneut ausgeführt wird.
- Bei manchen älteren Installationen landete eine direkte `pam_fprintd.so`-Zeile im eigenen
  Auth-Stack von `/etc/pam.d/sddm` (statt nur im separaten, parallel laufenden `kde-fingerprint`-
  Dienst, den dieses Projekt nutzt). Das reiht den Fingerabdruck-Check vor das Passwort ein –
  reagiert der Sensor nicht, kann die Eingabe des richtigen Passworts am SDDM-Anmeldebildschirm
  dadurch minutenlang hängen. `install.sh` erkennt und entfernt diese Zeile jetzt bei jedem Lauf
  automatisch.

## Danksagung
- [libfprint](https://gitlab.freedesktop.org/libfprint/libfprint) und fprintd
- [goodix-fp-linux-dev/libfprint](https://github.com/goodix-fp-linux-dev/libfprint) – der ursprüngliche Goodix-TLS-Treiber und SIGFM-Abgleich (Alexander Meiler, Matthieu Charette, Natasha England-Elbro, Timur Mangliev)
- [goodix-fp-linux-dev/goodix-fp-dump](https://github.com/goodix-fp-linux-dev/goodix-fp-dump) – Protokoll-Analyse und Sensor-Werkzeuge
- [0x00002a/libfprint](https://github.com/0x00002a/libfprint) – Fork des Treibers
- [buxel/libfprint](https://github.com/buxel/libfprint) – GF511/5110-Unterstützung, auf der dieser Patch aufbaut; AUR-Paket `libfprint-goodixtls511-git` (Chris Na)

## Lizenz
LGPL-2.1-or-later
