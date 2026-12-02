[English](TECHNICAL.md) · [Deutsch](TECHNICAL.de.md)

# What the patch fixes
| Problem in the fork | Fix |
|---|---|
| The sensor sends each image as **one 22 KiB TLS record**; GnuTLS/OpenSSL reject records > 16 KiB, so no image ever arrived | Handshake via OpenSSL, then own TLS 1.2 AES-128-GCM record decryption without size limit |
| This sensor variant is **132×112 px**; the driver assumed 88×80 (heap overflow) | Geometry detected from the frame size, 2 px border cropped → 128×108 |
| Finger-detect command was missing its opcode byte → overexposed images, constant false triggers | Fixed command format |
| **Firmware finger-down detection never fires for a real finger** on this variant (a finger *lowers* the signal) | Driver polls the sensor itself (~20×/s) and detects the finger on the host |
| 32-byte OTP: calibration registers were overwritten with zeros | DAC writes skipped for short OTP |
| Background subtraction overflowed; contrast stretch broken | Signed arithmetic, exact percentiles |
| Empty frames (noise) were enrolled as "fingerprints" | Presence check on the raw image |
| Cancelling (closing the app) left the device claimed forever | `cancel` handler in the driver |
| Leftover data from a cancelled session was read as a reply | Stale TLS records discarded |
| 20 touches needed to enroll | 6 touches (the larger sensor covers more area per touch) |
| Match threshold 7 | 10 |

Patch: `patches/goodix-5110-matebook.patch` against [buxel/libfprint](https://github.com/buxel/libfprint) @ `8c36740`.
Developer tools: `tools/gx.py` (direct sensor harness, needs [goodix-fp-dump](https://github.com/goodix-fp-linux-dev/goodix-fp-dump)), `tools/eval/` (offline matcher evaluation).

## Manual build (other distros)
Untested. Needs meson, ninja, git and the dev packages of glib2, gusb, gudev, gnutls, openssl, pixman, plus `fprintd`.
```bash
git clone https://github.com/buxel/libfprint.git && cd libfprint
git checkout 8c3674092ed29bfc6bf0fcf73b24fd821393508c
git apply /path/to/repo/patches/goodix-5110-matebook.patch
meson setup build --buildtype=release --prefix=/usr -Ddoc=false -Dgtk-examples=false \
      -Dintrospection=false -Dinstalled-tests=false -Dgoodixtls=enabled
ninja -C build && sudo ninja -C build install   # replaces the system libfprint
sudo systemctl restart fprintd
```
