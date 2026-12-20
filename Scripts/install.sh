#!/usr/bin/env bash
# Installs LuxuryWatch.saver for the current user. Usage: ./install.sh [path/to/LuxuryWatch.saver]
set -euo pipefail
SRC="${1:-$(dirname "$0")/../MacScreensaver/LuxuryWatch.saver}"
[[ -d "$SRC" ]] || { echo "Not found: $SRC"; exit 1; }
DEST="$HOME/Library/Screen Savers"
mkdir -p "$DEST"
rm -rf "$DEST/LuxuryWatch.saver"
cp -R "$SRC" "$DEST/"
# Downloaded (unsigned / un-notarized) bundles carry a quarantine flag that blocks loading.
xattr -dr com.apple.quarantine "$DEST/LuxuryWatch.saver" 2>/dev/null || true
echo "Installed to $DEST/LuxuryWatch.saver"
echo "Open System Settings > Screen Saver and choose 'LuxuryWatch'."
