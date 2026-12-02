"""Experiment harness for Goodix 27c6:5110 (GF_ST411SEC_APP_12118).
Usage: sudo .venv/bin/python -I gx.py <experiment> [outdir]
Uses goodix-fp-dump's USB protocol; TLS handshake via Python ssl (PSK),
record decryption done manually (sensor sends >16 KiB records)."""
import hashlib, hmac, os, ssl, struct, sys, tempfile, time, traceback

sys.path.insert(0, os.path.expanduser("~andreas/.goodix5117/goodix-fp-dump"))
import goodix, protocol  # noqa: E402
from cryptography.hazmat.primitives.ciphers.aead import AESGCM  # noqa: E402

OUT = sys.argv[2] if len(sys.argv) > 2 else "/tmp/gx"
os.makedirs(OUT, exist_ok=True)

DEVICE_CONFIG = bytes.fromhex(
    "701160712c9d2cc91ce518fd00fd00fd03ba000180ca000400840015b3860000"
    "c4880000ba8a0000b28c0000aa8e0000c19000bbbb9200b1b1940000a8960000"
    "b6980000009a000000d2000000d4000000d6000000d800000050000105d00000"
    "00700000007200785674003412200010402a0102042200012024003200800001"
    "005c008000560004205800030232000c02660003007c000058820080152a0182"
    "032200012024001400800001005c000001560004205800030232000c02660003"
    "007c0000588200801f2a0108005c008000540010016200040364001900660003"
    "007c0001582a0108005c0000015200080054000001660003007c00015800892e")


def step(name, fn, *a, **k):
    try:
        r = fn(*a, **k)
        print(f"  OK  {name}: {r.hex() if isinstance(r, (bytes, bytearray)) else r}")
        return r
    except Exception as e:  # noqa: BLE001
        print(f"  ERR {name}: {type(e).__name__}: {e}")
        return None


def read_pack(dev, timeout=2):
    """read one message pack, return (flags, payload)"""
    msg = dev.protocol.read(timeout=timeout)
    flags = msg[0]
    length = struct.unpack("<H", msg[1:3])[0]
    while len(msg) - 4 < length:
        msg += dev.protocol.read(timeout=timeout)
    return flags, msg[4:4 + length]


def prf(secret, label, seed, n):
    out, a = b"", label + seed
    while len(out) < n:
        a = hmac.new(secret, a, hashlib.sha256).digest()
        out += hmac.new(secret, a + label + seed, hashlib.sha256).digest()
    return out[:n]


class Tls:
    def __init__(self):
        self.keylog = tempfile.mktemp(dir=OUT, suffix=".keylog")
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.minimum_version = ctx.maximum_version = ssl.TLSVersion.TLSv1_2
        ctx.set_ciphers("PSK-AES128-GCM-SHA256")
        ctx.set_psk_server_callback(lambda ident: bytes(32), "Client_identity")
        ctx.keylog_filename = self.keylog
        self.inb, self.outb = ssl.MemoryBIO(), ssl.MemoryBIO()
        self.obj = ctx.wrap_bio(self.inb, self.outb, server_side=True)
        self.server_random = None
        self.seq = 1

    def feed(self, data):
        self.inb.write(data)
        try:
            self.obj.do_handshake()
            return True
        except ssl.SSLWantReadError:
            return False

    def out(self):
        d = self.outb.read()
        if self.server_random is None and len(d) > 11 + 32 and d[0] == 0x16 and d[5] == 0x02:
            self.server_random = d[11:43]
        return d

    def keys(self):
        line = [l for l in open(self.keylog) if l.startswith("CLIENT_RANDOM")][-1].split()
        cr, master = bytes.fromhex(line[1]), bytes.fromhex(line[2])
        kb = prf(master, b"key expansion", self.server_random + cr, 40)
        self.ckey, self.civ = kb[:16], kb[32:36]

    def decrypt(self, rec):
        assert rec[0] == 0x17, rec[:5].hex()
        ln = struct.unpack(">H", rec[3:5])[0]
        body = rec[5:5 + ln]
        for s in range(self.seq, self.seq + 16):
            aad = struct.pack(">QBBBH", s, 0x17, 3, 3, ln - 24)
            try:
                pt = AESGCM(self.ckey).decrypt(self.civ + body[:8], body[8:], aad)
                self.seq = s + 1
                return pt
            except Exception:  # noqa: BLE001
                continue
        raise ValueError("decrypt failed")


def connect_tls(dev):
    t = Tls()
    ch = dev.request_tls_connection()
    t.feed(ch)
    dev.protocol.write(goodix.encode_message_pack(t.out(), goodix.FLAGS_TRANSPORT_LAYER_SECURITY))
    done = False
    for _ in range(6):
        f, p = read_pack(dev)
        done = t.feed(p)
        if done:
            break
    dev.protocol.write(goodix.encode_message_pack(t.out(), goodix.FLAGS_TRANSPORT_LAYER_SECURITY))
    time.sleep(0.01)
    t.keys()
    print("  OK  TLS handshake, cipher", t.obj.cipher())
    return t


def get_image(dev, t, name, timeout=3):
    dev.protocol.write(goodix.encode_message_pack(
        goodix.encode_message_protocol(b"\x01\x00", goodix.COMMAND_MCU_GET_IMAGE)))
    f, p = read_pack(dev)  # ack
    f, p = read_pack(dev, timeout)
    pt = t.decrypt(p)
    open(f"{OUT}/{name}.bin", "wb").write(pt)
    px = decode(pt[8:-5])
    sat = sum(1 for x in px if x >= 4095)
    print(f"  IMG {name}: {len(pt)} B, {len(px)} px, sat={sat}, min={min(px)} max={max(px)} mean={sum(px)//len(px)}")
    return pt, px


def decode(d):
    px = []
    for i in range(0, len(d) - 5, 6):
        c = d[i:i + 6]
        px += [((c[0] & 0xf) << 8) + c[1], (c[3] << 4) + (c[0] >> 4),
               ((c[5] & 0xf) << 8) + c[2], (c[4] << 4) + (c[5] >> 4)]
    return px


def init(dev, otp_dac=None, config=DEVICE_CONFIG, chip_enable=True):
    step("nop", dev.nop)
    if chip_enable:
        step("enable_chip", dev.enable_chip, True)
        step("nop", dev.nop)
    step("firmware", dev.firmware_version)
    step("reset", dev.reset, True, False, 20)
    step("chip id", dev.read_sensor_register, 0x0000, 4)
    otp = step("otp", dev.read_otp)
    step("reset", dev.reset, True, False, 20)
    step("idle", dev.mcu_switch_to_idle_mode, 20)
    if otp_dac:
        for a, v in zip((0x220, 0x236, 0x238, 0x23a), otp_dac):
            step(f"wreg {a:#x}", dev.write_sensor_register, a, struct.pack("<H", v))
    if config is not None:
        step("upload config", dev.upload_config_mcu, config)
    step("powerdown freq", dev.set_powerdown_scan_frequency, 100)
    return otp


def main():
    exp = sys.argv[1]
    dev = goodix.Device(0x5110, protocol.USBProtocol)
    if exp == "probe":
        init(dev)
        t = connect_tls(dev)
        step("tls ok", dev.tls_successfully_established)
        step("query mcu", dev.query_mcu_state, b"\x55", True)
        step("fdt_mode 1", dev.mcu_switch_to_fdt_mode, bytes.fromhex("0d01aeaebfbfa4a4b8b8a8a8b7b7"), True)
        step("nav", dev.nav)
        step("fdt_mode 2", dev.mcu_switch_to_fdt_mode, bytes.fromhex("0d0180af80bf80a480b880a880b7"), True)
        step("reg 0x82", dev.read_sensor_register, 0x0082, 2)
        get_image(dev, t, "clear")
    elif exp == "bound":
        init(dev)
        t = connect_tls(dev)
        step("tls ok", dev.tls_successfully_established)
        step("query mcu", dev.query_mcu_state, b"\x55", True)
        step("fdt_mode 1", dev.mcu_switch_to_fdt_mode, bytes.fromhex("0d01aeaebfbfa4a4b8b8a8a8b7b7"), True)
        step("nav", dev.nav)
        boundary(dev)
    elif exp == "dyn":
        init(dev)
        t = connect_tls(dev)
        step("tls ok", dev.tls_successfully_established)
        step("query mcu", dev.query_mcu_state, b"\x55", True)
        step("fdt_mode 1", dev.mcu_switch_to_fdt_mode, bytes.fromhex("0d01aeaebfbfa4a4b8b8a8a8b7b7"), True)
        step("nav", dev.nav)
        margin = int(os.environ.get("MARGIN", "14"))
        for cyc in range(int(os.environ.get("CYC", "5"))):
            r = dev.mcu_switch_to_fdt_mode(bytes.fromhex("0d0180af80bf80a480b880a880b7"), True)
            base = struct.unpack("<6H", r[4:16])
            th = "".join(f"80{min(0xff, (b >> 1) - 0x1e + margin):02x}" for b in base)
            t0 = time.time()
            fired = fdt_try(dev, th, float(os.environ.get("WAIT", "10")))
            print(f"  cycle {cyc}: base={[hex(b) for b in base]} th={th} fired={fired} ({time.time()-t0:.1f}s)", flush=True)
    elif exp == "live":
        import io, contextlib
        init(dev)
        t = connect_tls(dev)
        step("tls ok", dev.tls_successfully_established)
        step("query mcu", dev.query_mcu_state, b"\x55", True)
        step("fdt_mode 1", dev.mcu_switch_to_fdt_mode, bytes.fromhex("0d01aeaebfbfa4a4b8b8a8a8b7b7"), True)
        step("nav", dev.nav)
        open(f"{OUT}/go", "w").write("go")
        t0 = time.time(); cal = None; i = 0
        while time.time() - t0 < float(os.environ.get("DUR", "45")):
            with contextlib.redirect_stdout(io.StringIO()):
                r = dev.mcu_switch_to_fdt_mode(bytes.fromhex("0d0180af80bf80a480b880a880b7"), True)
                pt, px = get_image(dev, t, f"live_{i:03d}")
            base = struct.unpack("<6H", r[4:16])
            if cal is None:
                cal = px
            W = 132
            res = [px[y*W+x] - cal[y*W+x] for y in range(2, 110) for x in range(2, 130)]
            m = sum(res)/len(res); sd = (sum((v-m)**2 for v in res)/len(res))**0.5
            print(f"  t={time.time()-t0:5.1f} base={[hex(b) for b in base]} mean={sum(px)//len(px)} resid_mean={m:7.1f} resid_sd={sd:6.1f}", flush=True)
            i += 1
    elif exp == "cfg":
        import io, contextlib
        c = os.environ.get("CFG", "none")
        cfg = None if c == "none" else open(c, "rb").read()
        with contextlib.redirect_stdout(io.StringIO()):
            init(dev, config=cfg)
            t = connect_tls(dev)
            dev.tls_successfully_established()
            dev.query_mcu_state(b"\x55", True)
            dev.mcu_switch_to_fdt_mode(bytes.fromhex("0d01aeaebfbfa4a4b8b8a8a8b7b7"), True)
            dev.nav()
        open(f"{OUT}/go", "w").write("go")
        t0 = time.time(); off = []; on = []; cal = None
        while time.time() - t0 < 10.5:
            with contextlib.redirect_stdout(io.StringIO()):
                r = dev.mcu_switch_to_fdt_mode(bytes.fromhex("0d0180af80bf80a480b880a880b7"), True)
                pt, px = get_image(dev, t, "x")
            tt = time.time() - t0
            base = struct.unpack("<6H", r[4:16])
            if cal is None: cal = px
            W = 132
            res = [px[y*W+x] - cal[y*W+x] for y in range(2, 110) for x in range(2, 130)]
            m = sum(res)/len(res); sd = (sum((v-m)**2 for v in res)/len(res))**0.5
            row = (sum(base), m, sd, sum(px)//len(px))
            if 1.0 < tt < 4.5: off.append(row)
            if 6.5 < tt < 10.5: on.append(row)
            if 6.5 < tt and len(on) == 1:
                open(f"{OUT}/on_{os.path.basename(c)}.bin", "wb").write(pt)
        avg = lambda L, i: sum(r[i] for r in L) / max(1, len(L))
        print(f"RESULT {os.path.basename(c):12s} off: base={avg(off,0):7.1f} rmean={avg(off,1):7.1f} rsd={avg(off,2):6.1f} mean={avg(off,3):6.0f} | on: base={avg(on,0):7.1f} rmean={avg(on,1):7.1f} rsd={avg(on,2):6.1f} mean={avg(on,3):6.0f}", flush=True)
    elif exp == "collect":
        import io, contextlib
        N = int(os.environ.get("N", "20")); TAG = os.environ.get("TAG", "a"); TXT = os.environ.get("TXT", "")
        say = lambda m: print(m, flush=True)
        with contextlib.redirect_stdout(io.StringIO()):
            init(dev)
            t = connect_tls(dev)
            dev.tls_successfully_established()
            dev.query_mcu_state(b"\x55", True)
            dev.mcu_switch_to_fdt_mode(bytes.fromhex("0d01aeaebfbfa4a4b8b8a8a8b7b7"), True)
            dev.nav()
        def lvl():
            with contextlib.redirect_stdout(io.StringIO()):
                r = dev.mcu_switch_to_fdt_mode(bytes.fromhex("0d0180af80bf80a480b880a880b7"), True)
            return sum(struct.unpack("<6H", r[4:16]))
        def img(name):
            with contextlib.redirect_stdout(io.StringIO()):
                return get_image(dev, t, name)
        idle = max(lvl() for _ in range(5))
        img(f"cal_{TAG}")
        i = 0
        say(f"# {TXT}<b>auflegen</b> (Berührung 1 von {N})")
        while i < N:
            hits = 0
            while hits < 2:
                v = lvl()
                if v > idle - 60: idle = max(idle, (idle * 7 + v) // 8)
                hits = hits + 1 if v < idle - 150 else 0
                time.sleep(0.05)
            img(f"{TAG}_{i:02d}")
            i += 1
            say(str(int(i * 100 / N)) if i < N else "99")
            say(f"# ✓ {i} von {N} – Finger <b>abheben</b>")
            while lvl() < idle - 60: time.sleep(0.05)
            if i < N: say(f"# {TXT}<b>leicht versetzt</b> wieder auflegen (Berührung {i+1} von {N})")
        say("100")
    elif exp == "fdt":
        init(dev)
        t = connect_tls(dev)
        step("tls ok", dev.tls_successfully_established)
        step("query mcu", dev.query_mcu_state, b"\x55", True)
        step("fdt_mode 1", dev.mcu_switch_to_fdt_mode, bytes.fromhex("0d01aeaebfbfa4a4b8b8a8a8b7b7"), True)
        step("nav", dev.nav)
        step("fdt_mode 2", dev.mcu_switch_to_fdt_mode, bytes.fromhex("0d0180af80bf80a480b880a880b7"), True)
        step("reg 0x82", dev.read_sensor_register, 0x0082, 2)
        get_image(dev, t, "clear")
        for name, th in [("ref", "80af80bf80a480b880a880b7"), ("high", "80ff80ff80ff80ff80ff80ff"), ("low", "802080208020802080208020")]:
            step("fdt_mode", dev.mcu_switch_to_fdt_mode, bytes.fromhex("0d01" + th), True)
            dev.protocol.write(goodix.encode_message_pack(goodix.encode_message_protocol(bytes.fromhex("0c01" + th), goodix.COMMAND_MCU_SWITCH_TO_FDT_DOWN)))
            read_pack(dev)  # ack
            t0 = time.time()
            try:
                f, p = read_pack(dev, 6)
                print(f"  FDT {name}: FIRED after {time.time()-t0:.2f}s: {p.hex()}")
            except Exception as e:  # noqa: BLE001
                print(f"  FDT {name}: no trigger in 6s ({type(e).__name__})")
                # cancel by switching mode
            step("fdt_up", dev.mcu_switch_to_fdt_up, bytes.fromhex("0e0180908 09a807b8095808c80a3".replace(" ","")))


def fdt_try(dev, th_hex, wait=1.0):
    dev.mcu_switch_to_fdt_mode(bytes.fromhex("0d01" + th_hex), True)
    dev.protocol.write(goodix.encode_message_pack(goodix.encode_message_protocol(bytes.fromhex("0c01" + th_hex), goodix.COMMAND_MCU_SWITCH_TO_FDT_DOWN)))
    read_pack(dev)
    try:
        f, p = read_pack(dev, wait)
        fired = True
    except Exception:  # noqa: BLE001
        fired = False
    dev.mcu_switch_to_fdt_up(bytes.fromhex("0e018090809a807b8095808c80a3"))
    return fired


def boundary(dev):
    import io, contextlib
    res = []
    for z in range(6):
        lo, hi = 0x00, 0xff   # lo fires, hi does not
        while hi - lo > 1:
            mid = (lo + hi) // 2
            th = "".join("80" + (f"{mid:02x}" if i == z else "ff") for i in range(6))
            with contextlib.redirect_stdout(io.StringIO()):
                fired = fdt_try(dev, th, 0.6)
            if fired:
                lo = mid
            else:
                hi = mid
        res.append(hi)
        print(f"  zone {z}: fires at <= {lo:#x}, quiet at >= {hi:#x}", flush=True)
    return res


if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback.print_exc()
