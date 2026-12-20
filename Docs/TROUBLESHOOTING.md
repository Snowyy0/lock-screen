# Troubleshooting

| Symptom | Fix |
|---|---|
| "can't be opened because Apple cannot check it" | Unsigned build. See INSTALL.md → Gatekeeper. |
| Not listed in System Settings | Confirm the file is in `~/Library/Screen Savers/LuxuryWatch.saver`; quit and reopen System Settings. |
| Black screen / "Metal is not available" | Mac has no Metal GPU, or `default.metallib` is missing from the bundle (rebuild). |
| Preview is blank in Settings | Known macOS behaviour: choose another saver and back; or `killall legacyScreenSaver`. |
| Old version still shows after reinstall | `killall legacyScreenSaver WallpaperAgent` then reopen Settings (macOS 14+). |
| Fan spins / high CPU after the saver ends (macOS 14+) | Known host-process bug; this saver exits its disposable host on `willstop`. If it persists: `killall legacyScreenSaver`. |
| Time is wrong | The saver reads the system clock; check System Settings → Date & Time. Time-zone changes apply automatically. |
| Settings do not persist | Reset with `defaults delete com.luxurywatch.screensaver`. |
