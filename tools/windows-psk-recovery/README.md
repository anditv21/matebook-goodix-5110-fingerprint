# Windows PSK recovery — use the sensor's key instead of resetting it

This is a **no-reflash alternative** to [`../dual-boot-psk-reset/`](../dual-boot-psk-reset/).

When Windows provisions the sensor it writes a **unique per-device TLS PSK**, so
the all-zero key this driver assumes no longer matches and TLS fails. The
`dual-boot-psk-reset` tool fixes that by **reflashing** the sensor
(`restore_51x0.py`, erase + write `GF_ST411SEC_APP_12118`) to reset the key back
to all-zero.

That works, but the erase/reflash is risky (no way to restore the original
firmware, an interrupted flash can brick the reader) and needs vendor firmware
that can't be shipped here. If you can boot the sensor under Windows once, you
can instead **recover the key Windows provisioned and keep it** — no erase, no
reflash, firmware untouched. The driver then reads that key from
`/etc/goodix-fp/psk.bin` (see the `goodix-5110-per-device-psk.patch`).

## Why it works

The vendor Windows driver provisions the PSK **in place**: a usbmon capture of a
clean Windows enrollment shows no erase (`0xa4`), no `write_firmware` (`0xf0`)
and no `check_firmware` (`0xf4`). Only the PSK is written (as a PRODUCTION TLV
of type `0xbb01`**`0002`**, encrypted-signed — not the `0xbb01`**`0003`**
white-box form, which is why writing the key back from Linux with
`preset_psk_write(0xbb010003, …)` never installs usable TLS material; see
[goodix-fp-dump#83](https://github.com/goodix-fp-linux-dev/goodix-fp-dump/issues/83)).

## Steps

1. **Provision/boot under Windows** (a real install or a throwaway, **offline**
   VM with the sensor passed through). Offline matters: it stops Windows Update
   from pulling a *different* driver version that would reflash. Install the
   vendor fingerprint driver whose firmware **matches** your sensor's current
   firmware (for `12120`: Goodix `1.1.124.17`/`.18`), set
   `HKLM\SOFTWARE\Goodix\FP\FirmwareUpdateSwitch = 0`, and enroll a finger. The
   driver provisions the PSK in place.

2. **Recover the raw 32-byte PSK** (inside Windows), with
   [`recover-psk.ps1`](recover-psk.ps1):

   ```powershell
   powershell -ExecutionPolicy Bypass -File recover-psk.ps1
   ```

   It unseals `C:\ProgramData\Goodix\Goodix_Cache.bin` — layout
   `[324-byte DPAPI blob][8-byte seed]` — rebuilding the 48-byte DPAPI entropy
   from the trailing seed via `gfspi.dll!generate_entropy2` (`+0x3F254` on
   `1.1.124.18`), then `CryptUnprotectData`. Its integrity check is itself proof
   the 32 bytes are the real key. The script writes them to
   `C:\ProgramData\Goodix\psk_recovered.txt`; copy that out of Windows.

3. **Install the key on Linux** as raw bytes or hex at `/etc/goodix-fp/psk.bin`
   (mode `0600`). The installer picks it up if you place it at the repo root as
   `psk.bin` or point `GOODIX_PSK` at it.

4. **(Optional) verify before enrolling** with
   [`test_handshake.py`](test_handshake.py) — runs the TLS-PSK handshake with
   the key and grabs one calibration image, writing nothing to the sensor:

   ```bash
   sudo systemctl stop fprintd
   sudo python3 test_handshake.py /etc/goodix-fp/psk.bin   # needs goodix-fp-dump; see header
   ```

Then enroll as usual. Validated end to end on a Huawei MateBook 14
(`GF_ST411SEC_APP_12120`): enroll + verify through fprintd/PAM, stock firmware
in place.

## Security

The recovered PSK is **unique to your device** — keep `/etc/goodix-fp/psk.bin`
root-only and never commit or share it. A per-device key is strictly better than
the public all-zero key. Nothing here bypasses the sensor's protections: it only
recovers, on a machine you control, a key your own device was provisioned with.

## Caveat

The DLL offset and `Goodix_Cache.bin` layout were read from Goodix package
`1.1.124.18`; other versions may differ and may need the offset re-derived.
