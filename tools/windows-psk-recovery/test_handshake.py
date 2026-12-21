"""Standalone check that a recovered per-device PSK works with the sensor.

Runs the GF511 activation + OpenSSL PSK-AES128-GCM-SHA256 TLS-PSK handshake with
the given key and pulls one calibration image. Writes NOTHING to the sensor (no
PSK write, no erase, no firmware). Use it to confirm a key before enrolling.

Key source (first that exists): argv[1], $GOODIX_TLS_PSK_FILE, /etc/goodix-fp/psk.bin.
Accepts 32 raw bytes or a 64-char hex string.
goodix-fp-dump is located via $GOODIX_FP_DUMP, else ~/.goodix5117/goodix-fp-dump
(same as the dual-boot-psk-reset tool), else a 'goodix-fp-dump' dir next to this file.

    sudo systemctl stop fprintd
    sudo python3 test_handshake.py /etc/goodix-fp/psk.bin
"""
import os
import socket
import struct
import subprocess
import sys


def find_fp_dump():
    for p in (os.environ.get("GOODIX_FP_DUMP"),
              os.path.expanduser("~/.goodix5117/goodix-fp-dump"),
              os.path.join(os.path.dirname(os.path.abspath(__file__)), "goodix-fp-dump")):
        if p and os.path.isdir(p):
            return p
    sys.exit("goodix-fp-dump not found; set $GOODIX_FP_DUMP to its checkout.")


def load_psk():
    cands = [a for a in sys.argv[1:2]]
    cands += [os.environ.get("GOODIX_TLS_PSK_FILE"), "/etc/goodix-fp/psk.bin"]
    for p in cands:
        if p and os.path.exists(p):
            raw = open(p, "rb").read().strip()
            try:
                key = bytes.fromhex(raw.decode())
            except ValueError:
                key = raw
            if len(key) != 32:
                sys.exit(f"{p}: expected a 32-byte key (raw or hex), got {len(key)}")
            return key
    sys.exit("No PSK file found (argv[1] / $GOODIX_TLS_PSK_FILE / /etc/goodix-fp/psk.bin).")


sys.path.insert(0, find_fp_dump())
import goodix  # noqa: E402
import tool    # noqa: E402
import driver_51x0 as D  # noqa: E402

PSK = load_psk()
CHIP = b"\xa2\x04\x25\x00"


def openssl_server():
    return subprocess.Popen(
        ["openssl", "s_server", "-nocert", "-psk", PSK.hex(),
         "-port", "4433", "-quiet", "-tls1_2",
         "-cipher", "PSK-AES128-GCM-SHA256:@SECLEVEL=0"],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT)


def main():
    print("Using the provided key (not shown). Nothing is written to the sensor.")
    device = D.init_device(0x5110)
    print("firmware:", device.firmware_version())

    tls_server = openssl_server()
    try:
        ok, number = device.reset(True, False, 20)
        if not ok:
            raise ValueError("reset failed")
        print("reset number:", number)
        if device.read_sensor_register(0x0000, 4) != CHIP:
            raise ValueError("chip id mismatch")
        otp = device.read_otp()
        if len(otp) < 64:
            raise ValueError("otp too short")

        ok, number = device.reset(True, False, 20)
        device.mcu_switch_to_idle_mode(20)
        device.write_sensor_register(0x0220, struct.pack("<H", otp[46] << 4 | 8))
        device.write_sensor_register(0x0236, struct.pack("<H", otp[47]))
        device.write_sensor_register(0x0238, struct.pack("<H", otp[48]))
        device.write_sensor_register(0x023a, struct.pack("<H", otp[49]))
        if not device.upload_config_mcu(D.DEVICE_CONFIG):
            raise ValueError("upload_config_mcu failed")
        if not device.set_powerdown_scan_frequency(100):
            raise ValueError("set_powerdown_scan_frequency failed")

        tls_client = socket.socket()
        tls_client.connect(("localhost", 4433))
        try:
            tool.connect_device(device, tls_client)
            device.tls_successfully_established()
            print("\n*** TLS handshake SUCCEEDED - this key matches the sensor. ***\n")

            device.query_mcu_state(b"\x55", True)
            device.mcu_switch_to_fdt_mode(
                b"\x0d\x01\xae\xae\xbf\xbf\xa4\xa4\xb8\xb8\xa8\xa8\xb7\xb7", True)
            device.nav()
            device.mcu_switch_to_fdt_mode(
                b"\x0d\x01\x80\xaf\x80\xbf\x80\xa3\x80\xb7\x80\xa7\x80\xb6", True)
            device.read_sensor_register(0x0082, 2)
            tls_client.sendall(device.mcu_get_image(
                b"\x01\x00", goodix.FLAGS_TRANSPORT_LAYER_SECURITY))
            tool.write_pgm(
                tool.decode_image(tls_server.stdout.read(10573)[8:-5]),
                D.SENSOR_WIDTH, D.SENSOR_HEIGHT, "clear.pgm")
            print("Wrote clear.pgm (calibration image). The key and imaging path work.")
        finally:
            tls_client.close()
    finally:
        tls_server.terminate()


if __name__ == "__main__":
    main()
