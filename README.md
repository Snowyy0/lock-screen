# Watch — native macOS 3D screensaver

A real `ScreenSaverView` (`.saver` bundle) that renders a 3D steel watch on a white background in Metal,
always showing the live system time. The dial design is an original work; no third-party brand names or logos are used.

![preview](Docs/preview.png)
*Blender/Cycles preview of the asset (hands posed at 10:10:35). It is not a screenshot of the Metal renderer.*

## Status — read this first

| Area | State |
|---|---|
| Blender scene, materials, exports (blend / FBX / GLB / USDZ) | **Built and run** on Blender 5.3 |
| Mesh export for Metal + asset validation (`Scripts/validate_assets.py`) | **Passes** |
| Swift + Metal sources compile into a universal (arm64 + x86_64) `.saver` on a hosted Mac runner | **Passes in CI** |
| Rendering, System Settings preview, config sheet, multi-display, performance | **Untested on a real Mac** |
| Code signing / notarization | **Not done.** Scripts are prepared; nothing is signed or notarized |

## Build on a Mac (or use the GitHub Actions workflow)
```
brew install xcodegen
Scripts/build.sh          # -> MacScreensaver/LuxuryWatch.saver (arm64 + x86_64)
Scripts/install.sh        # -> ~/Library/Screen Savers
Scripts/package.sh        # -> dist/LuxuryWatch-0.1.0.zip (signs only if DEVELOPER_ID is set)
```
First test checklist: it appears under System Settings → Screen Saver; preview renders; Options sheet opens;
hands match the real time; moving the mouse stops it.

## Regenerate assets (Blender 4.2+)
`Scripts/regenerate_assets.ps1` runs `Blender/scripts/create_watch.py`, which builds the scene, writes
`Assets/Models/watch.json|bin` (what Metal loads) and the exports, then validates and copies to `MacScreensaver/Resources`.

## Design
- White dial, applied bold 3-6-9 numerals, triangle at 12, baton markers with lume inlays, bold 5-minute ticks,
  silver bevelled hands (ring-and-spokes hour hand, sword minute hand, lollipop second hand).
- Dial text is original ("WATCH", "AUTOMATIC", "EXPEDITION").
- Hierarchy: `WatchRoot › Dial, OuterRing, Numerals, HourMarkers, MinuteTrack, HourHand, MinuteHand, SecondHand, CenterPin`
  (+ lume inlay parts, `DialPrint`, `Background`). Hands are separate meshes pivoting at the dial centre.
- `ClockController` computes hand angles from `Date()` every frame (no accumulation); time-zone changes are followed automatically.
- Rendering: GGX PBR, procedural studio environment for metal reflections, 4x MSAA, planar hand shadows. 30 fps.
- Preferences (`ScreenSaverDefaults`): ticking second hand, background brightness, watch size, live preview, Restore Defaults.

## Notes
- Bundle ID `com.luxurywatch.screensaver` is a placeholder; change it in `project.yml` before release.
- macOS 14+ can leave the screensaver host running; the saver exits its disposable host on `willstop` (verify on a Mac).
