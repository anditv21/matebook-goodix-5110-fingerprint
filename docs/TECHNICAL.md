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

## KWallet unlock

KWallet is encrypted with a key derived from the login password, so a fingerprint
login cannot normally unlock it. The integration does not store the password; it
stores only the derived key, sealed to the machine's TPM.

**Key derivation** (same as `pam_kwallet.c`): PBKDF2-HMAC-SHA512, 50 000 rounds,
56-byte output, salt read as raw bytes from `~/.local/share/kwalletd/kdewallet.salt`.
The GUI derives the key, verifies it against a temporary copy of `kdewallet.kwl`
in a private D-Bus session, then passes it to the root helper.

**Sealing:** `kwallet-key seal <file>` runs through `pkexec`, rejects files that are
not owned by the caller or not exactly 56 bytes, and stores the key with
`systemd-creds encrypt --name=goodix-wallet-$uid --with-key=auto` as
`/var/lib/goodix-fingerprint/kwallet-$uid.cred` (root, mode 0600). `--with-key=auto`
uses the host key and the TPM2 when available. Unprivileged `systemd-creds --user`
was not used because it cannot use the TPM.

**PAM:** the installer appends

```
session optional pam_exec.so quiet /usr/local/lib/goodix-fingerprint/kwallet-pam
```

after the `pam_kwallet5` session line in `/etc/pam.d/sddm`. For a password login
`pam_kwallet5` has already started `ksecretd` and exported `PAM_KWALLET5_LOGIN`
(via `pam_putenv`), so the helper exits immediately. For a fingerprint login that
variable is unset. The root helper decrypts the credential, drops to the user with
`setpriv`, and starts `/usr/bin/ksecretd --pam-login` with the key on a pipe. The
unprivileged `kwallet-unlock` helper waits for `/run/user/$uid/bus`, forwards the
session environment over ksecretd's Unix socket (the handshake
`/usr/lib/pam_kwallet_init` normally does), and ksecretd opens the wallet with
`KWallet::Backend::openPreHashed`. On `close_session` the helper stops ksecretd.

Files: `kwallet/kwallet-key` (root), `kwallet/kwallet-pam` (root, PAM),
`kwallet/kwallet-unlock` (user, Python). Only classic Blowfish wallets named
`kdewallet` are supported; GPG-encrypted wallets are not.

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
