# Installing Luxury Watch

1. Unzip the download.
2. Double-click **LuxuryWatch.saver**, or run `./install.sh` in Terminal (copies it to `~/Library/Screen Savers/`).
3. Open **System Settings → Screen Saver**, scroll to **Other** (or the list), select **LuxuryWatch**.
   Click **Options…** to pick smooth/ticking seconds, background brightness and watch size.
4. Set **Start Screen Saver when inactive** to your preferred delay.

## Gatekeeper (unsigned builds)
Builds that are not Developer-ID signed and notarized are blocked when downloaded. Check `BUILD-INFO.txt`
in the zip for the build state. For an unsigned build either run `./install.sh` (it clears the quarantine flag),
or run `xattr -dr com.apple.quarantine ~/Library/Screen\ Savers/LuxuryWatch.saver`, or open
System Settings → Privacy & Security → **Open Anyway** after the first blocked attempt.

## Uninstall
`./uninstall.sh`, or delete `~/Library/Screen Savers/LuxuryWatch.saver`.
