#!/bin/bash
# Adds the fingerprint indicator to the KDE Plasma lock screen.
# Run as root. Re-run automatically by a pacman hook after plasma-desktop updates.
set -e
D="${GOODIX_LOCKSCREEN_DIR:-/usr/share/plasma/shells/org.kde.plasma.desktop/contents/lockscreen}"
SRC="${GOODIX_SHARE_DIR:-/usr/local/share/goodix-fingerprint}/lockscreen"
[ -f "$D/MainBlock.qml" ] || { echo "plasma lock screen not found ($D) – skipping"; exit 0; }
install -m644 "$SRC/FingerprintFeedback.qml" "$D/FingerprintFeedback.qml"
if ! grep -q "FingerprintFeedback {}" "$D/MainBlock.qml"; then
  python3 - "$D/MainBlock.qml" <<'PY'
import sys, re
p = sys.argv[1]; s = open(p).read()
pat = re.compile(r'    FailableLabel \{\n        kind: ScreenLocker\.Authenticator\.Fingerprint\n.*?\n    \}\n', re.S)
s2, n = pat.subn('    FingerprintFeedback {}\n', s, count=1)
if n != 1:
    sys.exit("MainBlock.qml layout changed – fingerprint label not found, indicator not added")
open(p, 'w').write(s2)
PY
fi
echo "fingerprint indicator added to the KDE lock screen"
