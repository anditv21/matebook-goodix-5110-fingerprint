[English](TECHNICAL.md) · [Deutsch](TECHNICAL.de.md)

# Was der Patch behebt
| Problem im Fork | Lösung |
|---|---|
| Der Sensor schickt jedes Bild als **einen 22-KiB-TLS-Record**; GnuTLS/OpenSSL lehnen Records über 16 KiB ab, also kam nie ein Bild an | Handshake über OpenSSL, danach eigene Entschlüsselung (TLS 1.2, AES-128-GCM) ohne Größenlimit |
| Diese Sensor-Variante hat **132×112 px**; der Treiber erwartete 88×80 (Heap-Überlauf) | Bildgröße wird aus der Datenmenge erkannt, 2 px Rand abgeschnitten → 128×108 |
| Beim Finger-Erkennungs-Befehl fehlte das Opcode-Byte → überbelichtete Bilder, ständige Fehlauslösungen | Befehlsformat korrigiert |
| **Die Finger-Erkennung der Firmware löst bei einem echten Finger nie aus** (ein Finger *senkt* das Signal) | Der Treiber fragt den Sensor selbst ab (~20×/s) und erkennt den Finger auf dem Rechner |
| 32-Byte-OTP: Kalibrier-Register wurden mit Nullen überschrieben | DAC-Schreibzugriffe bei kurzem OTP übersprungen |
| Hintergrund-Abzug lief über, Kontrastanpassung kaputt | Vorzeichenbehaftete Rechnung, exakte Perzentile |
| Leere Bilder (Rauschen) wurden als „Fingerabdruck“ gespeichert | Anwesenheits-Prüfung am Rohbild |
| Abbrechen (App schließen) ließ das Gerät dauerhaft belegt | `cancel`-Funktion im Treiber |
| Reste einer abgebrochenen Sitzung wurden als Antwort gelesen | Veraltete TLS-Records werden verworfen |
| 20 Berührungen zum Einrichten nötig | 6 Berührungen (der größere Sensor erfasst mehr Fläche pro Berührung) |
| Abgleich-Schwelle 7 | 10 |

Patch: `patches/goodix-5110-matebook.patch` gegen [buxel/libfprint](https://github.com/buxel/libfprint) @ `8c36740`.
Entwickler-Werkzeuge: `tools/gx.py` (direkter Sensor-Test, braucht [goodix-fp-dump](https://github.com/goodix-fp-linux-dev/goodix-fp-dump)), `tools/eval/` (Offline-Auswertung des Abgleichs).

## KWallet-Entsperrung

KWallet wird mit einem Schlüssel verschlüsselt, der aus dem Anmelde-Passwort
abgeleitet wird. Eine Fingerabdruck-Anmeldung kann es deshalb normalerweise nicht
entsperren. Die Integration speichert nicht das Passwort, sondern nur den
abgeleiteten Schlüssel – versiegelt mit dem TPM des Rechners.

**Schlüsselableitung** (wie in `pam_kwallet.c`): PBKDF2-HMAC-SHA512, 50 000
Runden, 56 Byte Ausgabe, Salt als Rohbytes aus
`~/.local/share/kwalletd/kdewallet.salt`. Die GUI leitet den Schlüssel ab, prüft
ihn an einer temporären Kopie von `kdewallet.kwl` in einer privaten D-Bus-Sitzung
und übergibt ihn an den Root-Helfer.

**Versiegeln:** `kwallet-key seal <Datei>` läuft über `pkexec`, lehnt Dateien ab,
die nicht dem Aufrufer gehören oder nicht genau 56 Byte groß sind, und speichert
den Schlüssel mit `systemd-creds encrypt --name=goodix-wallet-$uid --with-key=auto`
als `/var/lib/goodix-fingerprint/kwallet-$uid.cred` (root, Modus 0600).
`--with-key=auto` nutzt den Host-Schlüssel und, falls vorhanden, das TPM2.
`systemd-creds --user` wurde nicht verwendet, weil es das TPM nicht nutzen kann.

**PAM:** Der Installer hängt

```
session optional pam_exec.so quiet /usr/local/lib/goodix-fingerprint/kwallet-pam
```

hinter die `pam_kwallet5`-Sitzungszeile in `/etc/pam.d/sddm`. Bei einer
Passwort-Anmeldung hat `pam_kwallet5` bereits `ksecretd` gestartet und
`PAM_KWALLET5_LOGIN` exportiert (über `pam_putenv`); der Helfer beendet sich dann
sofort. Bei einer Fingerabdruck-Anmeldung fehlt diese Variable. Der Root-Helfer
entschlüsselt die Credential-Datei, wechselt mit `setpriv` zum Benutzer und startet
`/usr/bin/ksecretd --pam-login`, dem der Schlüssel über eine Pipe übergeben wird.
Der unprivilegierte Helfer `kwallet-unlock` wartet auf `/run/user/$uid/bus` und
übergibt die Sitzungsumgebung über ksecretds Unix-Socket – denselben Handshake,
den sonst `/usr/lib/pam_kwallet_init` macht. ksecretd öffnet das Wallet mit
`KWallet::Backend::openPreHashed`. Bei `close_session` wird ksecretd beendet.

Dateien: `kwallet/kwallet-key` (root), `kwallet/kwallet-pam` (root, PAM),
`kwallet/kwallet-unlock` (Benutzer, Python). Unterstützt werden nur klassische
Blowfish-Wallets namens `kdewallet`; GPG-verschlüsselte Wallets nicht.

## Manuell bauen (andere Distros)
Ungetestet. Benötigt meson, ninja, git und die Entwicklerpakete von glib2, gusb, gudev, gnutls, openssl, pixman, dazu `fprintd`.
```bash
git clone https://github.com/buxel/libfprint.git && cd libfprint
git checkout 8c3674092ed29bfc6bf0fcf73b24fd821393508c
git apply /pfad/zum/repo/patches/goodix-5110-matebook.patch
meson setup build --buildtype=release --prefix=/usr -Ddoc=false -Dgtk-examples=false \
      -Dintrospection=false -Dinstalled-tests=false -Dgoodixtls=enabled
ninja -C build && sudo ninja -C build install   # ersetzt das System-libfprint
sudo systemctl restart fprintd
```
