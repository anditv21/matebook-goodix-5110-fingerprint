"""Safe, read-only PSK digest check. Does NOT attempt a TLS handshake
(which wedges the device until a full reboot if the PSK doesn't match).

If "matches expected PMK_HASH" prints False, run restore_51x0.py in this
same folder (see ../../README.md, section "Dual-boot with Windows")."""
import os
import sys
sys.path.insert(0, os.environ.get(
    "GOODIX_FP_DUMP", os.path.expanduser("~/.goodix5117/goodix-fp-dump")
))
import goodix, protocol

EXPECTED_PMK_HASH = (
    "ba1a86037c1d3c71c3af344955bd69a9a9861d9e911fa24985b677e8dbd72d43")

dev = goodix.Device(0x5110, protocol.USBProtocol)
dev.nop()
dev.enable_chip(True)
print("firmware:", dev.firmware_version())
success, flags, psk = dev.preset_psk_read(0xbb020003)
print("read ok:", success, "flags:", hex(flags))
print("psk digest:", psk.hex())
print("matches expected PMK_HASH:", psk.hex() == EXPECTED_PMK_HASH)
