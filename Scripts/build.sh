#!/usr/bin/env bash
# macOS only. Requires Xcode (command line tools are not enough: Metal compiler) and XcodeGen.
#   brew install xcodegen
set -euo pipefail
cd "$(dirname "$0")/.."
[[ "$(uname)" == "Darwin" ]] || { echo "build.sh must run on macOS with Xcode."; exit 1; }

# keep Resources in sync with the Blender/Python pipeline output
cp Assets/Models/watch.json Assets/Models/watch.bin MacScreensaver/Resources/

xcodegen generate
xcodebuild -project LuxuryWatch.xcodeproj -scheme LuxuryWatch -configuration Release \
  -derivedDataPath build CODE_SIGNING_ALLOWED=YES CODE_SIGN_IDENTITY="-" \
  ARCHS="arm64 x86_64" ONLY_ACTIVE_ARCH=NO build

SAVER="build/Build/Products/Release/LuxuryWatch.saver"
mkdir -p MacScreensaver && rm -rf MacScreensaver/LuxuryWatch.saver && cp -R "$SAVER" MacScreensaver/LuxuryWatch.saver
echo "Architectures: $(lipo -archs MacScreensaver/LuxuryWatch.saver/Contents/MacOS/LuxuryWatch)"
test -f MacScreensaver/LuxuryWatch.saver/Contents/Resources/default.metallib && echo "metallib present"
echo "Built MacScreensaver/LuxuryWatch.saver"
