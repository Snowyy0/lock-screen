#!/usr/bin/env bash
# Creates dist/LuxuryWatch-<version>.zip for Gumroad. macOS only.
# Optional signing + notarization (only if you have an Apple Developer account):
#   export DEVELOPER_ID="Developer ID Application: Your Name (TEAMID)"
#   export NOTARY_PROFILE="my-notary-profile"   # created with: xcrun notarytool store-credentials
set -euo pipefail
cd "$(dirname "$0")/.."
VERSION="${VERSION:-0.1.0}"
SAVER="MacScreensaver/LuxuryWatch.saver"
[[ -d "$SAVER" ]] || { echo "Run Scripts/build.sh first"; exit 1; }
STATE="UNSIGNED (ad-hoc). Gatekeeper will warn; see INSTALL.md."

if [[ -n "${DEVELOPER_ID:-}" ]]; then
  codesign --force --deep --options runtime --timestamp --sign "$DEVELOPER_ID" "$SAVER"
  codesign --verify --deep --strict "$SAVER"
  STATE="Developer ID signed"
  if [[ -n "${NOTARY_PROFILE:-}" ]]; then
    ditto -c -k --keepParent "$SAVER" build/notarize.zip
    xcrun notarytool submit build/notarize.zip --keychain-profile "$NOTARY_PROFILE" --wait
    xcrun stapler staple "$SAVER"
    spctl -a -vv -t install "$SAVER" || true
    STATE="Developer ID signed + notarized (verify with spctl above)"
  fi
fi

OUT="dist/LuxuryWatch-$VERSION"
rm -rf dist && mkdir -p "$OUT"
cp -R "$SAVER" "$OUT/"
cp Scripts/install.sh Scripts/uninstall.sh "$OUT/"
cp Docs/INSTALL.md Docs/TROUBLESHOOTING.md Docs/preview.png "$OUT/"
echo "Build state: $STATE" > "$OUT/BUILD-INFO.txt"
(cd dist && ditto -c -k --keepParent "LuxuryWatch-$VERSION" "LuxuryWatch-$VERSION.zip")
echo "dist/LuxuryWatch-$VERSION.zip  [$STATE]"
