# Goodix 27c6:5110 fingerprint sensor on Linux

**English** · [Deutsch](README.de.md)

Gets the fingerprint sensor of the **Huawei MateBook 14 2021** working on Linux, including the KDE lock screen and KWallet unlock.

**What it is:** a patch for [libfprint](https://fprint.freedesktop.org/), the user-space library behind `fprintd`.
It is not a kernel driver and it doesn't flash firmware. Mainline libfprint doesn't support this sensor.
A community driver already existed, but it didn't work on this sensor variant. This patch fixes it. → [Technical details](docs/TECHNICAL.md)

## Compatibility

Check your sensor with `lsusb | grep 27c6`. It must show **`27c6:5110`**.

| Device | Status |
|---|---|
| MateBook 14 2021 (KLVL-WXX9) | ✅ tested |
| MateBook D14 / D15 / D16, MateBook 14 AMD 2020 (reported to have `27c6:5110`) | ❓ untested, should work |
| Other Goodix IDs | ❌ not supported |

**Distros:** the installer works on Arch and Arch-based systems (Manjaro, EndeavourOS, …). On other distros you'd have to [build it manually](docs/TECHNICAL.md#manual-build-other-distros).
**Desktop:** KDE Plasma 6 has been tested. GNOME should work, but is untested.

## Install

```bash
git clone https://github.com/anditv21/matebook-goodix-5110-fingerprint.git
cd matebook-goodix-5110-fingerprint
./install.sh            # add --lang de for German
```

Then open **"Fingerprint"** from the app menu, pick one or more fingers and touch the sensor 6 times per finger.
Under **Manage fingers** you can see your enrolled fingers, re-scan one, or delete single fingers or all of them.
To unlock, rest your finger on the sensor (the power button on the MateBook 14) while the lock screen is open.

If the install fails, the installer shows the failed step and the log file (`~/.cache/goodix-fingerprint/`).

To uninstall, run `./uninstall.sh`. Adding `--purge` also deletes your saved fingerprints.

## KWallet

KWallet normally derives its encryption key from your login password. A fingerprint
login never sees that password, so the wallet stays locked afterwards. The
installer adds a small PAM session hook for this; to use it, open
**Fingerprint → Unlock KWallet with fingerprint** and enter your wallet password
(usually your login password) once.

The app derives the wallet key, checks it against a copy of the wallet, and stores
only that key — TPM-sealed with `systemd-creds`. The password itself is not stored.
At the next login the hook starts `ksecretd` with the key, so the wallet is already
unlocked. Run the setup again after changing your wallet/login password.

Supported: the standard Blowfish wallet named `kdewallet` on KDE Plasma 6 with SDDM.
GPG-encrypted wallets are not supported. If the app shows no KWallet entry, KWallet
is not installed.

## Dual-boot with Windows

If Windows is installed alongside Linux on the same machine, it can silently
rewrite the sensor's internal TLS key (PSK) the next time you boot into it.
Linux then can't talk to the sensor anymore: enrollment/unlock fails with
`enroll-unknown-error` or a TLS/cipher error in the log, and the sensor stops
responding to anything (even a USB reset or suspend/resume) until you reboot.

This is recoverable without reinstalling anything. Two options:

- **Reset the key** (reflash the sensor back to the all-zero factory PSK) — see
  [`tools/dual-boot-psk-reset/`](tools/dual-boot-psk-reset/).
- **Keep the key** (recover the PSK Windows provisioned and use it, no reflash)
  — see [`tools/windows-psk-recovery/`](tools/windows-psk-recovery/). The driver
  reads a per-device key from `/etc/goodix-fp/psk.bin` when present.

## Known issues
- Recognition is a bit less reliable than on Windows: about 1 in 20 touches needs a second try.
- Dual-booting Windows can break the sensor on Linux until you re-run the fix above.
- On some older installs, `/etc/pam.d/sddm` ended up with a direct `pam_fprintd.so` line in its
  own auth stack (instead of only the separate, parallel `kde-fingerprint` service this project
  uses). That serializes fingerprint before password, so if the sensor doesn't respond, typing
  your correct password at the SDDM login screen can still hang for minutes. `install.sh` now
  detects and removes that line automatically on every run.

## Credits
- [libfprint](https://gitlab.freedesktop.org/libfprint/libfprint) and fprintd
- [goodix-fp-linux-dev/libfprint](https://github.com/goodix-fp-linux-dev/libfprint) – the original Goodix TLS driver and SIGFM matcher (Alexander Meiler, Matthieu Charette, Natasha England-Elbro, Timur Mangliev)
- [goodix-fp-linux-dev/goodix-fp-dump](https://github.com/goodix-fp-linux-dev/goodix-fp-dump) – protocol research and sensor tools
- [0x00002a/libfprint](https://github.com/0x00002a/libfprint) – fork of the driver
- [buxel/libfprint](https://github.com/buxel/libfprint) – GF511/5110 support this patch is based on, AUR package `libfprint-goodixtls511-git` (Chris Na)

## License
LGPL-2.1-or-later
