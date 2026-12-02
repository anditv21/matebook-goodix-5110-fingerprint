# Goodix 27c6:5110 fingerprint sensor on Linux

**English** · [Deutsch](README.de.md)

Gets the fingerprint sensor of the **Huawei MateBook 14 2021** working on Linux, including the KDE lock screen.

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

## Known issues
- Recognition is a bit less reliable than on Windows: about 1 in 20 touches needs a second try.

## Credits
- [libfprint](https://gitlab.freedesktop.org/libfprint/libfprint) and fprintd
- [goodix-fp-linux-dev/libfprint](https://github.com/goodix-fp-linux-dev/libfprint) – the original Goodix TLS driver and SIGFM matcher (Alexander Meiler, Matthieu Charette, Natasha England-Elbro, Timur Mangliev)
- [goodix-fp-linux-dev/goodix-fp-dump](https://github.com/goodix-fp-linux-dev/goodix-fp-dump) – protocol research and sensor tools
- [0x00002a/libfprint](https://github.com/0x00002a/libfprint) – fork of the driver
- [buxel/libfprint](https://github.com/buxel/libfprint) – GF511/5110 support this patch is based on, AUR package `libfprint-goodixtls511-git` (Chris Na)

## License
LGPL-2.1-or-later
