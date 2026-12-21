#!/bin/bash
# Installer for the Goodix 27c6:5110 fingerprint sensor (Huawei MateBook 14 2021 and others).
# https://github.com/anditv21/matebook-goodix-5110-fingerprint
#
#   ./install.sh                 interactive (English)
#   ./install.sh --lang de       interactive (Deutsch)
#   ./install.sh --yes           accept all defaults, no questions
#   ./install.sh --no-lockscreen skip the KDE lock screen indicator
#   ./install.sh --no-kwallet    skip the KWallet fingerprint unlock
#   ./install.sh --no-enroll     don't open the enrollment window at the end
#
# Everything is logged to ~/.cache/goodix-fingerprint/install-<date>.log
set -Eeuo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SHARE=/usr/local/share/goodix-fingerprint
LIB=/usr/local/lib/goodix-fingerprint
BIN=/usr/local/bin/goodix-fingerprint
PKGNAME=libfprint-goodix5110
LOG_DIR="${XDG_CACHE_HOME:-$HOME/.cache}/goodix-fingerprint"
LOG="$LOG_DIR/install-$(date +%Y%m%d-%H%M%S).log"
BUILD_DIR="$LOG_DIR/build"
mkdir -p "$LOG_DIR"

LANG_CODE="" ; ASSUME_YES=0 ; WANT_LOCKSCREEN=1 ; WANT_ENROLL=1 ; WANT_KWALLET=1
while [ $# -gt 0 ]; do
  case "$1" in
    --lang) LANG_CODE="${2:-en}"; shift ;;
    --lang=*) LANG_CODE="${1#--lang=}" ;;
    -y|--yes) ASSUME_YES=1 ;;
    --no-lockscreen) WANT_LOCKSCREEN=0 ;;
    --no-kwallet) WANT_KWALLET=0 ;;
    --no-enroll) WANT_ENROLL=0 ;;
    -h|--help) sed -n '2,12p' "$0"; exit 0 ;;
    *) echo "Unknown option: $1"; exit 2 ;;
  esac
  shift
done

# ------------------------------------------------------------------ output
if [ -t 1 ]; then B=$'\e[1m'; G=$'\e[32m'; Y=$'\e[33m'; R=$'\e[31m'; N=$'\e[0m'; else B= G= Y= R= N=; fi
exec 3>&1                                    # 3 = real terminal
exec > >(tee -a "$LOG") 2>&1                 # everything else: terminal + log
log()  { printf '%s %s\n' "$(date '+%T')" "$*" >> "$LOG"; }
say()  { printf '%s\n' "$*"; }
ok()   { printf '%s✔%s %s\n' "$G" "$N" "$*"; }
warn() { printf '%s!%s %s\n' "$Y" "$N" "$*"; }
step() { CURRENT_STEP="$*"; printf '\n%s==> %s%s\n' "$B" "$*" "$N"; }
CURRENT_STEP="start"

on_error() {
  local rc=$? line=${1:-?} cmd=${2:-?}
  printf '\n%s✘ %s%s\n' "$R" "$(T failed)" "$N"
  printf '   %s: %s\n   %s: %s (line %s, exit %s)\n' "$(T step)" "$CURRENT_STEP" "$(T command)" "$cmd" "$line" "$rc"
  printf '   %s: %s\n\n' "$(T logfile)" "$LOG"
  printf '%s\n' "$(T report)"
  exit "$rc"
}
trap 'on_error $LINENO "$BASH_COMMAND"' ERR

# ------------------------------------------------------------------ language
if [ -z "$LANG_CODE" ] && [ "$ASSUME_YES" = 0 ] && [ -t 0 ]; then
  printf '\nLanguage / Sprache:\n  [1] English (default)\n  [2] Deutsch\n> ' >&3
  read -r a || a=""
  [ "$a" = 2 ] && LANG_CODE=de || LANG_CODE=en
fi
[ "$LANG_CODE" = de ] || LANG_CODE=en

T() {
  if [ "$LANG_CODE" = de ]; then
    case "$1" in
      intro) echo "Installiert den gepatchten Treiber, die Einrichtungs-App und (optional) die Anzeige auf dem KDE-Sperrbildschirm.";;
      failed) echo "Installation fehlgeschlagen.";;
      step) echo "Schritt";; command) echo "Befehl";; logfile) echo "Protokoll";;
      report) echo "Details stehen im Protokoll.";;
      s_check) echo "System prüfen";;
      no_root) echo "Bitte NICHT als root starten – das Skript fragt selbst nach dem sudo-Passwort.";;
      no_arch) echo "Dieses Skript unterstützt nur Arch Linux und Arch-basierte Systeme (pacman).";;
      sensor_ok) echo "Sensor gefunden:";;
      sensor_missing) echo "Kein Goodix 27c6:5110 gefunden. Trotzdem fortfahren?";;
      sudo_ask) echo "Für die Installation wird sudo benötigt.";;
      s_deps) echo "Abhängigkeiten installieren";;
      s_build) echo "Treiber bauen (dauert 1–3 Minuten)";;
      s_install) echo "Treiber installieren";;
      replacing) echo "Ersetze vorhandenes Paket:";;
      restore) echo "Installation fehlgeschlagen – stelle das originale libfprint wieder her.";;
      s_gui) echo "Einrichtungs-App installieren";;
      s_kwallet) echo "KWallet-Entsperrung";;
      kwallet_skip) echo "KWallet nicht gefunden – übersprungen.";;
      kwallet_on) echo "KWallet wird nach einer Fingerabdruck-Anmeldung automatisch entsperrt (Einrichtung in der App).";;
      kwallet_pam) echo "PAM-Sitzung für KWallet ergänzt.";;
      kwallet_already) echo "PAM-Sitzung für KWallet ist bereits eingerichtet.";;
      kwallet_off) echo "KWallet-Entsperrung auf Wunsch übersprungen.";;
      s_lock) echo "KDE-Sperrbildschirm";;
      lock_q) echo "Fingerabdruck-Anzeige auf dem KDE-Sperrbildschirm installieren?";;
      lock_skip) echo "Kein KDE Plasma gefunden – übersprungen.";;
      pam_note) echo "Sperrbildschirm: 5 Versuche / 5 Minuten statt 3 / 30 s.";;
      s_sddm_fix) echo "SDDM-Anmeldung prüfen";;
      sddm_fix_done) echo "Veraltete direkte Fingerabdruck-Prüfung aus der SDDM-Anmeldung entfernt (blockierte sonst die Passworteingabe, wenn der Sensor nicht reagiert).";;
      sddm_fix_clean) echo "SDDM-Anmeldung ist bereits sauber.";;
      s_service) echo "Dienst neu starten";;
      done) echo "Fertig!";;
      start_app) echo "Starte die App „Fingerprint“ aus dem Startmenü, um Finger einzurichten.";;
      enroll_q) echo "Jetzt Finger einrichten?";;
      yes_no) echo "[J/n]";; no_yes) echo "[j/N]";;
      *) echo "$1";;
    esac
  else
    case "$1" in
      intro) echo "Installs the patched driver, the enrollment app and (optionally) the KDE lock screen indicator.";;
      failed) echo "Installation failed.";;
      step) echo "Step";; command) echo "Command";; logfile) echo "Log file";;
      report) echo "See the log file for details.";;
      s_check) echo "Checking system";;
      no_root) echo "Please do NOT run this as root – the script asks for your sudo password itself.";;
      no_arch) echo "This script only supports Arch Linux and Arch-based systems (pacman).";;
      sensor_ok) echo "Sensor found:";;
      sensor_missing) echo "No Goodix 27c6:5110 found. Continue anyway?";;
      sudo_ask) echo "sudo is needed for the installation.";;
      s_deps) echo "Installing dependencies";;
      s_build) echo "Building the driver (takes 1–3 minutes)";;
      s_install) echo "Installing the driver";;
      replacing) echo "Replacing installed package:";;
      restore) echo "Installation failed – restoring the original libfprint.";;
      s_gui) echo "Installing the enrollment app";;
      s_kwallet) echo "KWallet unlock";;
      kwallet_skip) echo "KWallet not found – skipped.";;
      kwallet_on) echo "KWallet is unlocked automatically after a fingerprint login (set it up in the app).";;
      kwallet_pam) echo "Added the KWallet PAM session hook.";;
      kwallet_already) echo "The KWallet PAM session hook is already installed.";;
      kwallet_off) echo "KWallet unlock skipped as requested.";;
      s_lock) echo "KDE lock screen";;
      lock_q) echo "Install the fingerprint indicator on the KDE lock screen?";;
      lock_skip) echo "KDE Plasma not found – skipped.";;
      pam_note) echo "Lock screen: 5 attempts / 5 minutes instead of 3 / 30 s.";;
      s_sddm_fix) echo "Checking SDDM login";;
      sddm_fix_done) echo "Removed a stale direct fingerprint check from the SDDM login (it used to block password entry when the sensor wasn't responding).";;
      sddm_fix_clean) echo "SDDM login is already clean.";;
      s_service) echo "Restarting the service";;
      done) echo "Done!";;
      start_app) echo "Open the app \"Fingerprint\" from your application menu to enroll fingers.";;
      enroll_q) echo "Enroll fingers now?";;
      yes_no) echo "[Y/n]";; no_yes) echo "[y/N]";;
      *) echo "$1";;
    esac
  fi
}

# ask "question" default(y|n)
ask() {
  local q="$1" def="$2" a
  [ "$ASSUME_YES" = 1 ] && { [ "$def" = y ]; return; }
  [ -t 0 ] || { [ "$def" = y ]; return; }
  if [ "$def" = y ]; then printf '%s %s ' "$q" "$(T yes_no)" >&3; else printf '%s %s ' "$q" "$(T no_yes)" >&3; fi
  read -r a || a=""
  log "ask: $q -> '$a'"
  case "$a" in
    "") [ "$def" = y ] ;;
    [yYjJ]*) return 0 ;;
    *) return 1 ;;
  esac
}

say "${B}Goodix 27c6:5110 fingerprint installer${N}"
say "$(T intro)"
say "$(T logfile): $LOG"
log "args: lang=$LANG_CODE yes=$ASSUME_YES lockscreen=$WANT_LOCKSCREEN kwallet=$WANT_KWALLET enroll=$WANT_ENROLL repo=$REPO_DIR"

# ------------------------------------------------------------------ checks
step "$(T s_check)"
[ "$(id -u)" -ne 0 ] || { say "$(T no_root)"; exit 1; }
command -v pacman >/dev/null || { say "$(T no_arch)"; exit 1; }
log "os: $(. /etc/os-release; echo "$PRETTY_NAME")  kernel: $(uname -r)"
log "vendor: $(cat /sys/class/dmi/id/sys_vendor 2>/dev/null) $(cat /sys/class/dmi/id/product_name 2>/dev/null)"
SENSOR=""
for d in /sys/bus/usb/devices/*; do
  [ "$(cat "$d/idVendor" 2>/dev/null)" = 27c6 ] && [ "$(cat "$d/idProduct" 2>/dev/null)" = 5110 ] && SENSOR="$d"
done
if [ -n "$SENSOR" ]; then
  ok "$(T sensor_ok) 27c6:5110 ($(cat "$SENSOR/product" 2>/dev/null | xargs || echo Goodix))"
else
  ask "$Y!$N $(T sensor_missing)" n || exit 1
fi
say "$(T sudo_ask)"
sudo -n true 2>/dev/null || sudo -v
( while kill -0 "$$" 2>/dev/null; do sudo -n true; sleep 20; done ) </dev/null >/dev/null 2>&1 3>&- &
SUDO_KEEPALIVE=$!
trap 'kill $SUDO_KEEPALIVE 2>/dev/null || true; pkill -P $SUDO_KEEPALIVE 2>/dev/null || true' EXIT

# ------------------------------------------------------------------ deps
step "$(T s_deps)"
DEPS=(base-devel git meson pkgconf glib2 glib2-devel gnutls libgudev libgusb openssl pixman fprintd zenity python)
sudo pacman -S --needed --noconfirm "${DEPS[@]}"
ok "pacman: ${DEPS[*]}"

# ------------------------------------------------------------------ build
step "$(T s_build)"
rm -rf "$BUILD_DIR"; mkdir -p "$BUILD_DIR"
cp "$REPO_DIR/packaging/PKGBUILD" "$REPO_DIR/patches/goodix-5110-matebook.patch" \
   "$REPO_DIR/patches/goodix-5110-per-device-psk.patch" "$BUILD_DIR/"
cd "$BUILD_DIR"
makepkg -f --noconfirm --nocheck
cd "$REPO_DIR"
PKG=$(ls "$BUILD_DIR"/$PKGNAME-[0-9]*.pkg.tar.zst | head -1)
ok "$(basename "$PKG")"

# ------------------------------------------------------------------ install
step "$(T s_install)"
OLD=()
for p in libfprint libfprint-goodixtls-git libfprint-goodixtls511-git libfprint-goodixtls511-git-debug; do
  if pacman -Qq "$p" >/dev/null 2>&1 && [ "$(pacman -Qq "$p")" = "$p" ]; then OLD+=("$p"); fi
done
if [ ${#OLD[@]} -gt 0 ]; then
  say "$(T replacing) ${OLD[*]}"
  sudo pacman -Rdd --noconfirm "${OLD[@]}"
fi
if ! sudo pacman -U --noconfirm "$PKG"; then
  warn "$(T restore)"
  sudo pacman -S --noconfirm libfprint || true
  false
fi
ok "$PKGNAME $(pacman -Q $PKGNAME | cut -d' ' -f2)"

# ------------------------------------------------------------ per-device PSK
# If this sensor carries a unique (Windows-provisioned) PSK rather than the
# all-zero factory key, the driver reads it from /etc/goodix-fp/psk.bin. Install
# one if the user placed it at $REPO_DIR/psk.bin or pointed $GOODIX_PSK at it.
# See tools/windows-psk-recovery/ for how to recover it without reflashing.
PSK_SRC="${GOODIX_PSK:-$REPO_DIR/psk.bin}"
if [ -f "$PSK_SRC" ]; then
  sudo install -Dm600 "$PSK_SRC" /etc/goodix-fp/psk.bin
  ok "per-device PSK -> /etc/goodix-fp/psk.bin"
fi

# ------------------------------------------------------------------ app
step "$(T s_gui)"
sudo install -Dm755 "$REPO_DIR/gui/goodix-fingerprint" "$BIN"
sudo install -Dm644 "$REPO_DIR/gui/goodix-fingerprint.desktop" /usr/local/share/applications/goodix-fingerprint.desktop
mkdir -p "${XDG_CONFIG_HOME:-$HOME/.config}/goodix-fingerprint"
echo "$LANG_CODE" > "${XDG_CONFIG_HOME:-$HOME/.config}/goodix-fingerprint/lang"
command -v update-desktop-database >/dev/null && sudo update-desktop-database -q /usr/local/share/applications || true
ok "$BIN"

# ------------------------------------------------------------------ kwallet
step "$(T s_kwallet)"
if [ "$WANT_KWALLET" = 0 ]; then
  say "$(T kwallet_off)"
elif [ ! -x /usr/bin/ksecretd ] || [ ! -f /usr/lib/security/pam_kwallet5.so ]; then
  say "$(T kwallet_skip)"
else
  sudo install -Dm755 "$REPO_DIR/kwallet/kwallet-key" "$LIB/kwallet-key"
  sudo install -Dm755 "$REPO_DIR/kwallet/kwallet-pam" "$LIB/kwallet-pam"
  sudo install -Dm755 "$REPO_DIR/kwallet/kwallet-unlock" "$LIB/kwallet-unlock"

  PAM=/etc/pam.d/sddm
  HOOK="session     optional    pam_exec.so quiet $LIB/kwallet-pam  # goodix-fingerprint kwallet"
  if [ ! -f "$PAM" ]; then
    say "$(T kwallet_skip)"
  elif grep -q 'goodix-fingerprint kwallet' "$PAM"; then
    ok "$(T kwallet_already)"
  else
    tmp=$(mktemp)
    awk -v hook="$HOOK" '
      { line[NR] = $0 }
      /^[[:space:]]*-?[[:space:]]*session[[:space:]]+[^#]*pam_kwallet5\.so/ { at = NR }
      END {
        for (i = 1; i <= NR; i++) {
          print line[i]
          if (i == at) print hook
        }
        if (!at) print hook
      }' "$PAM" > "$tmp"
    sudo install -m644 -o root -g root "$tmp" "$PAM"
    rm -f "$tmp"
    ok "$(T kwallet_pam)"
  fi
  ok "$(T kwallet_on)"
fi

# ------------------------------------------------------------------ lock screen
step "$(T s_lock)"
if [ ! -d /usr/share/plasma/shells/org.kde.plasma.desktop/contents/lockscreen ]; then
  say "$(T lock_skip)"
elif [ "$WANT_LOCKSCREEN" = 1 ] && ask "$(T lock_q)" y; then
  sudo install -Dm644 "$REPO_DIR/lockscreen/FingerprintFeedback.qml" "$SHARE/lockscreen/FingerprintFeedback.qml"
  sudo install -Dm755 "$REPO_DIR/lockscreen/apply-lockscreen.sh" "$SHARE/lockscreen/apply-lockscreen.sh"
  sudo cp -n /usr/share/plasma/shells/org.kde.plasma.desktop/contents/lockscreen/MainBlock.qml \
          "$SHARE/lockscreen/MainBlock.qml.orig" 2>/dev/null || true
  sudo "$SHARE/lockscreen/apply-lockscreen.sh"
  sudo install -Dm644 "$REPO_DIR/lockscreen/kde-lockscreen-fingerprint.hook" /etc/pacman.d/hooks/kde-lockscreen-fingerprint.hook
  # install our PAM override unless the user has an own, different one
  if [ -f /usr/lib/pam.d/kde-fingerprint ] && { [ ! -f /etc/pam.d/kde-fingerprint ] || grep -q "pam_fprintd.so max-tries=" /etc/pam.d/kde-fingerprint; }; then
    sudo install -m644 "$REPO_DIR/lockscreen/kde-fingerprint.pam" /etc/pam.d/kde-fingerprint
    ok "$(T pam_note)"
  fi
  ok "$(T s_lock)"
fi

# --------------------------------------------------- stale direct SDDM fprintd check
# The fingerprint indicator above (and the lock screen) already get working
# biometric auth in parallel with the password, via the separate
# "kde-fingerprint" PAM service that KDE's own Authenticators API drives.
# An earlier, cruder approach instead put `pam_fprintd.so` directly into
# /etc/pam.d/sddm's own auth stack, BEFORE the password check. Since it's not
# parallel, that serializes things: if the sensor doesn't respond (e.g. after
# a dual-booted Windows re-provisioned it, see tools/dual-boot-psk-reset/),
# the SDDM login screen can sit for minutes even after a correct password is
# typed, before it ever reaches the password check. Clean that up if found.
step "$(T s_sddm_fix)"
if [ -f /etc/pam.d/sddm ] && grep -qE '^[[:space:]]*auth[[:space:]]+(sufficient|required|requisite)[[:space:]]+pam_fprintd\.so' /etc/pam.d/sddm; then
  sudo cp -a /etc/pam.d/sddm "/etc/pam.d/sddm.bak-before-sddm-fprintd-fix-$(date +%Y%m%d%H%M%S)"
  tmp=$(mktemp)
  grep -vE '^[[:space:]]*auth[[:space:]]+(sufficient|required|requisite)[[:space:]]+pam_fprintd\.so' /etc/pam.d/sddm > "$tmp"
  sudo install -m644 -o root -g root "$tmp" /etc/pam.d/sddm
  rm -f "$tmp"
  ok "$(T sddm_fix_done)"
else
  ok "$(T sddm_fix_clean)"
fi

# ------------------------------------------------------------------ service
step "$(T s_service)"
sudo systemctl restart fprintd.service 2>/dev/null || true   # D-Bus activated; may not be running
ok "fprintd"

printf '\n%s%s%s\n' "$G$B" "$(T done)" "$N"
say "$(T start_app)"
say "$(T logfile): $LOG"

if [ "$WANT_ENROLL" = 1 ] && [ -n "${WAYLAND_DISPLAY:-}${DISPLAY:-}" ] && ask "$(T enroll_q)" y; then
  GOODIX_FP_LANG="$LANG_CODE" setsid "$BIN" --enroll >/dev/null 2>&1 < /dev/null &
fi
