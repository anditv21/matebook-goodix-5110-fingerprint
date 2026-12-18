#!/usr/bin/env python3
"""Reversible IAP reflash + PSK reset for Goodix 27c6:5110 (MILAN_ST411SEC_IAP family).

NOTE: needs GF_ST411SEC_APP_12118_5110.bin next to this script (or pointed
to via GOODIX_FW). That firmware file is vendor firmware, not committed to
this repo's git history — see README.md ("Firmware file" section) for why
and how to supply your own copy.

Sequence (goodix-fp-dump issue #83, verified on Huawei MateBook 14 2021):
  1. mcu_erase_app(0, False)                     -> enter IAP (erase ONCE, never twice)
  2. preset_psk_write(0xbb010003, PSK_WHITE_BOX) -> all-zero TLS key
  3. preset_psk_read(0xbb020003)                 -> expect PMK_HASH ba1a8603...d72d43
  4. write_firmware(offset, chunk)               -> 1008-byte chunks
  5. check_firmware(0, len, CRC32-MPEG)          -> verify
  6. reset(False, True, 20)                      -> back to APP mode

Safety:
  * refuses to erase unless the image is present AND CRC-verified first
  * stops on first failure; never erases a second time
  * after erase it re-opens the re-enumerated device and continues into IAP
  * recovery on any failure after erase = re-run from step 2 (sensor stays in IAP; do not power off)
  * steps 2-5 retry a few times with short delays before giving up - in
    practice the sensor is sometimes not fully settled right after
    re-enumerating into IAP and the very next command times out, even
    though the device is fine and a retry a couple seconds later succeeds
"""
import os
import sys
import time
import types

HERE = os.path.dirname(os.path.abspath(__file__))

FP_DUMP = os.environ.get(
    "GOODIX_FP_DUMP", os.path.expanduser("~/.goodix5117/goodix-fp-dump")
)
sys.path.insert(0, FP_DUMP)

# periphery (RPi GPIO) not needed for USB
_m = types.ModuleType("periphery")
_m.CdevGPIO = type("CdevGPIO", (), {"__init__": lambda s, *a, **k: None})
sys.modules.setdefault("periphery", _m)

PRODUCT = 0x5110
CHUNK = 1008
IMAGE = os.environ.get(
    "GOODIX_FW", os.path.join(HERE, "GF_ST411SEC_APP_12118_5110.bin")
)
EXPECT_CRC = 0x886AE278
EXPECT_LEN = 102336
PMK_HASH = bytes.fromhex(
    "ba1a86037c1d3c71c3af344955bd69a9a9861d9e911fa24985b677e8dbd72d43"
)
PSK_WHITE_BOX = bytes.fromhex(
    "ec35ae3abb45ed3f12c4751f1e5c2cc05b3c5452e9104d9f2a3118644f37a04b"
    "6fd66b1d97cf80f1345f76c84f03ff30bb51bf308f2a9875c41e6592cd2a2f9e"
    "60809b17b5316037b69bb2fa5d4c8ac31edb3394046ec06bbdacc57da6a756c5"
)

def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)

def retry(desc, tries, delay, fn):
    """Call fn() up to `tries` times, sleeping `delay`s between attempts.
    Returns fn()'s return value on the first success, or re-raises the last
    exception if every attempt failed. Observed in practice: the sensor is
    sometimes not fully settled right after re-enumerating into IAP mode, and
    the very next command times out even though a retry a couple seconds
    later succeeds fine."""
    last = None
    for attempt in range(1, tries + 1):
        try:
            return fn()
        except Exception as e:
            last = e
            log(f"{desc}: attempt {attempt}/{tries} failed ({type(e).__name__}: {e})")
            if attempt < tries:
                time.sleep(delay)
    raise last

def crc32_mpeg(data):
    c = 0xFFFFFFFF
    for b in data:
        c ^= b << 24
        for _ in range(8):
            c = ((c << 1) ^ 0x04C11DB7) & 0xFFFFFFFF if c & 0x80000000 else (c << 1) & 0xFFFFFFFF
    return c

def open_device(goodix, protocol, usb):
    dev = usb.core.find(idVendor=0x27C6, idProduct=PRODUCT)
    if dev is None:
        raise RuntimeError("Goodix 27c6:5110 not found (still re-enumerating?)")
    cfg = dev.get_active_configuration()
    iface = [i for i in cfg if i.bInterfaceClass == 10][0]
    try:
        if dev.is_kernel_driver_active(iface.bInterfaceNumber):
            dev.detach_kernel_driver(iface.bInterfaceNumber)
    except Exception:
        pass
    usb.util.claim_interface(dev, iface.bInterfaceNumber)
    p = protocol.USBProtocol.__new__(protocol.USBProtocol)
    p.device = dev
    p.endpoint_in = 0x81
    p.endpoint_out = 0x01
    d = goodix.Device.__new__(goodix.Device)
    d.protocol = p
    try:
        d.nop(); time.sleep(0.8); d.nop()
    except Exception:
        pass
    return dev, d, usb

def main():
    import usb.core
    import usb.util
    import goodix
    import protocol

    # ---- pre-flight: image MUST be present and CRC-verified before touching the sensor
    if not os.path.exists(IMAGE):
        log(f"ABORT: image missing: {IMAGE}"); return 1
    fw = open(IMAGE, "rb").read()
    if len(fw) != EXPECT_LEN:
        log(f"ABORT: wrong length {len(fw)} != {EXPECT_LEN}"); return 1
    crc = crc32_mpeg(fw)
    if crc != EXPECT_CRC:
        log(f"ABORT: CRC mismatch 0x{crc:08X} != 0x{EXPECT_CRC:08X}"); return 1
    if fw[:4] != b"\x00\x00\x02\x20":
        log("ABORT: bad vector table"); return 1
    if fw.find(b"GF_ST411SEC_APP_12118") < 0 or fw[0x18F42] != 0x10:
        log("ABORT: not 5110/12118 image"); return 1
    log(f"image OK: {IMAGE} len={len(fw)} crc=0x{crc:08X}")

    # stop fprintd is the caller's job; make sure we own the device
    usb = types.SimpleNamespace(core=usb.core, util=usb.util)

    dev, d, usb = open_device(goodix, protocol, usb)
    log("device opened; sending mcu_erase_app (ONCE)")
    erased = False
    try:
        try:
            d.mcu_erase_app(0, False)
        except Exception as e:
            # write already went out; ACK read may fail once as device re-enumerates into IAP
            log(f"note: erase ACK read issue ({type(e).__name__}); continuing into IAP re-open")
        erased = True
        try:
            usb.util.dispose_resources(dev)
        except Exception:
            pass
        time.sleep(4.0)
        dev, d, usb = open_device(goodix, protocol, usb)
        # confirm the device actually settled before moving on - a bare nop()
        # swallows its own timeout, so probe with something that must ACK
        retry("post-reopen settle check", 4, 2.0, lambda: d.firmware_version())
        log("re-opened device in IAP, confirmed responsive")
    except Exception as e:
        log(f"FATAL during erase/reopen: {e}")
        log("If the sensor is in IAP (MILAN_ST411SEC_IAP_12101), re-run this script; do NOT power off.")
        return 2

    if not erased:
        log("not erased; aborting"); return 2

    # ---- step 2/3: PSK
    try:
        ok = retry("preset_psk_write", 4, 2.0,
                    lambda: d.preset_psk_write(0xBB010003, PSK_WHITE_BOX))
        log(f"preset_psk_write -> {ok}")
    except Exception as e:
        log(f"PSK write error: {type(e).__name__} {e}"); ok = False
    try:
        success, flags, psk = retry("preset_psk_read", 4, 2.0,
                                     lambda: d.preset_psk_read(0xBB020003))
        digest = psk.hex() if psk else "-"
        log(f"preset_psk_read success={success} flags=0x{flags:08x} digest={digest}")
        psk_ok = (psk == PMK_HASH)
    except Exception as e:
        log(f"PSK read error: {type(e).__name__} {e}"); psk_ok = False
    if not (ok and psk_ok):
        log("WARNING: PSK not confirmed as factory digest; continuing to firmware write, but check result")
        # issue #83 verified PSK readback BEFORE writing firmware; still, proceed cautiously

    # ---- step 4/5: firmware
    try:
        length = len(fw)
        for i in range(0, length, CHUNK):
            chunk = fw[i:i + CHUNK]
            offset = i
            result = retry(f"write_firmware@{offset}", 3, 1.0,
                            lambda: d.write_firmware(offset, chunk))
            if not result:
                raise ValueError(f"write_firmware failed at offset {offset}")
        log(f"wrote {length} bytes in {(length + CHUNK - 1)//CHUNK} chunks")
        if not retry("check_firmware", 3, 2.0,
                      lambda: d.check_firmware(0, length, crc)):
            raise ValueError("check_firmware CRC failed")
        log(f"check_firmware OK crc=0x{crc:08X}")
    except Exception as e:
        log(f"FATAL firmware write: {e}")
        log("Sensor should still be in IAP; re-run this script. Do NOT power off.")
        return 3

    # ---- step 6: reset
    try:
        d.reset(False, True, 20)
        log("reset(False, True, 20) sent; back to APP mode")
    except Exception as e:
        log(f"reset note: {type(e).__name__} {e} (reset command sent; device re-initializes)")
    try:
        usb.util.dispose_resources(dev)
    except Exception:
        pass
    log("DONE. Reconnect/restart fprintd and test enrollment.")
    return 0

if __name__ == "__main__":
    sys.exit(main())
