# Dual-boot PSK reset (Windows re-provisioning)

If you dual-boot Windows on the same sensor, Windows can silently rewrite the
sensor's internal TLS PSK (its session key). This patch hardcodes an all-zero
PSK on the Linux side, which only works while the sensor's PSK still matches
that assumption. After Windows changes it, you'll see:

- `fprintd-enroll` / lockscreen unlock fails with `enroll-unknown-error` or
  `Command timed out: 0x96`
- the GUI shows "Enrollment failed" with a TLS/cipher error in
  `~/.local/state/goodix-fingerprint/gui.log`

This is **not** a hardware fault and does not need a reinstall.

## Firmware file (not in this repo)

`restore_51x0.py` needs `GF_ST411SEC_APP_12118_5110.bin` next to it — the
exact, checksum-verified application firmware for this sensor/firmware
version (102336 bytes, CRC32-MPEG `0x886AE278`). It's **not committed here**
(it's Goodix/Huawei vendor firmware, not our code) and must stay local-only;
`.gitignore` already excludes `*.bin`. It was originally obtained by dumping
it off this exact device before anything went wrong. Keep your own copy
somewhere safe (outside this repo) and copy it into this folder before
running the script — or point `GOODIX_FW=/path/to/it` at it via the
environment instead.

## Fix

1. **Reboot** (required — a failed TLS attempt or a PSK-related protocol
   error wedges the sensor on the USB level until a real cold boot; a soft
   USB reset, PCI controller rebind, or S3 suspend/resume does *not* recover
   it).
2. Stop fprintd and run the restore script **once, as the very first thing
   that touches the sensor this boot** (the sensor only tolerates one
   continuous session per power cycle — don't run any other USB tool against
   it first):
   ```bash
   sudo systemctl stop fprintd
   python3 -m venv .venv && .venv/bin/pip install pyusb crcmod pycryptodome python-periphery spidev
   git clone https://github.com/goodix-fp-linux-dev/goodix-fp-dump ~/.goodix5117/goodix-fp-dump
   cp /path/to/your/GF_ST411SEC_APP_12118_5110.bin .   # see "Firmware file" above
   sudo .venv/bin/python restore_51x0.py
   ```
3. If it prints `DONE. Reconnect/restart fprintd and test enrollment.`:
   ```bash
   sudo systemctl start fprintd
   fprintd-enroll -f right-index-finger "$USER"   # no timeout wrapper — needs ~6 uninterrupted touches
   ```

`check_psk.py` is a read-only diagnostic (safe, never wedges the device) to
confirm whether this is actually the problem before rebooting:
```bash
sudo .venv/bin/python check_psk.py
# "matches expected PMK_HASH: False" -> yes, this is it, follow the steps above
```

## What the restore script does

`restore_51x0.py` erases the sensor's application firmware (entering its
bootloader/IAP mode — this is reversible and intended, not a brick), writes
the correct PSK, reflashes `GF_ST411SEC_APP_12118_5110.bin` (the exact,
checksum-verified firmware for this sensor/firmware version — included in
this folder), verifies the CRC, and resets back to normal mode. It refuses
to run at all if the firmware file doesn't match the expected length, CRC32,
and header exactly, so it can't brick the sensor with a wrong file.

If it fails partway through (after the erase step), the sensor is left in
IAP/bootloader mode — do **not** power it off; just re-run the script.

Source: [goodix-fp-dump issue #83](https://github.com/goodix-fp-linux-dev/goodix-fp-dump/issues/83),
verified on the Huawei MateBook 14 2021 (KLVL-WXX9) on 2026-12-10.
