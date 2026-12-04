#!/bin/bash
# Removes everything install.sh added and restores the stock libfprint.
# https://github.com/anditv21/matebook-goodix-5110-fingerprint
#   ./uninstall.sh              keep enrolled fingerprints
#   ./uninstall.sh --purge      also delete your enrolled fingerprints
set -Eeuo pipefail
LOG_DIR="${XDG_CACHE_HOME:-$HOME/.cache}/goodix-fingerprint"; mkdir -p "$LOG_DIR"
LOG="$LOG_DIR/uninstall-$(date +%Y%m%d-%H%M%S).log"
exec > >(tee -a "$LOG") 2>&1
trap 'echo; echo "✘ Failed at line $LINENO: $BASH_COMMAND"; echo "  Log: $LOG"; exit 1' ERR
[ "$(id -u)" -ne 0 ] || { echo "Please run as your normal user (not root)."; exit 1; }
PURGE=0; [ "${1:-}" = --purge ] && PURGE=1
SHARE=/usr/local/share/goodix-fingerprint
LOCK=/usr/share/plasma/shells/org.kde.plasma.desktop/contents/lockscreen

echo "==> Removing fingerprint data" ; [ $PURGE = 1 ] && fprintd-delete "$(id -un)" || echo "   (kept – use --purge to delete)"
echo "==> Removing lock screen indicator"
sudo rm -f /etc/pacman.d/hooks/kde-lockscreen-fingerprint.hook "$LOCK/FingerprintFeedback.qml"
grep -qs "pam_fprintd.so max-tries=" /etc/pam.d/kde-fingerprint && sudo rm -f /etc/pam.d/kde-fingerprint
if [ -f "$LOCK/MainBlock.qml" ] && grep -q "FingerprintFeedback {}" "$LOCK/MainBlock.qml"; then
  sudo pacman -S --noconfirm plasma-desktop          # restores the original MainBlock.qml
fi
echo "==> Removing the app"
sudo rm -rf "$SHARE" /usr/local/bin/goodix-fingerprint /usr/local/share/applications/goodix-fingerprint.desktop
echo "==> Removing KWallet fingerprint unlock"
if [ -f /etc/pam.d/sddm ] && grep -q 'goodix-fingerprint kwallet' /etc/pam.d/sddm; then
  tmp=$(mktemp)
  grep -v 'goodix-fingerprint kwallet' /etc/pam.d/sddm > "$tmp"
  sudo install -m644 -o root -g root "$tmp" /etc/pam.d/sddm
  rm -f "$tmp"
fi
# stop a ksecretd that a fingerprint login may have started, but only if the
# pid file really points at ksecretd owned by the user whose runtime dir it is
for pf in /run/user/[0-9]*/goodix-wallet.pid; do
  [ -r "$pf" ] || continue
  pid=$(cat "$pf" 2>/dev/null) || continue
  case "$pid" in ''|*[!0-9]*) continue;; esac
  uid=$(basename "$(dirname "$pf")")
  [ "$(readlink "/proc/$pid/exe" 2>/dev/null)" = /usr/bin/ksecretd ] || continue
  [ "$(stat -c %u "/proc/$pid" 2>/dev/null)" = "$uid" ] || continue
  sudo kill "$pid" 2>/dev/null || true
  sudo rm -f "$pf" "$(dirname "$pf")/goodix-wallet.socket"
done
sudo rm -rf /usr/local/lib/goodix-fingerprint /var/lib/goodix-fingerprint
echo "   (your wallet data was not touched)"
echo "==> Restoring stock libfprint"
if pacman -Qq libfprint-goodix5110 >/dev/null 2>&1; then
  sudo pacman -Rdd --noconfirm libfprint-goodix5110 $(pacman -Qq libfprint-goodix5110-debug 2>/dev/null || true)
  sudo pacman -S --noconfirm libfprint
fi
sudo systemctl restart fprintd.service 2>/dev/null || true
echo; echo "✔ Uninstalled. Log: $LOG"
