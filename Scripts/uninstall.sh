#!/usr/bin/env bash
set -euo pipefail
rm -rf "$HOME/Library/Screen Savers/LuxuryWatch.saver"
defaults delete com.luxurywatch.screensaver 2>/dev/null || true
echo "Removed LuxuryWatch.saver"
