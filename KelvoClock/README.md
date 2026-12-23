# Kelvo Clock

A full-screen analog clock for Windows (screen saver) and iPhone/iPad (app and widgets). Kelvo is a placeholder name.

| Folder | What it is |
|---|---|
| `art/` | `generate_faces.py` models every part as a height map from measured geometry, lights it from straight above and writes the layers. `compare.py` puts the result beside the reference images. |
| `assets/` | Generated layers and `faces.json`, shared by both apps |
| `windows/` | WPF app. `python build.py` writes `dist/KelvoClock.exe`, using the compiler built into Windows |
| `ios/` | SwiftUI app and widgets. Compiles for the simulator on GitHub (first on 2026-12-23), not yet run on a device or simulator. Building it needs a Mac with Xcode |

**Change the name or dial text:** edit the constants at the top of `art/generate_faces.py`, then run it, `windows/build.py` and `ios/make_assets.py`.

**Build for iOS on a Mac:** `brew install xcodegen`, then `cd ios && xcodegen`, and open `KelvoClock.xcodeproj`. Replace `com.example.kelvo` in `project.yml` and choose your signing team.
The `Kelvo Clock iOS build` workflow at the repository root does a simulator build on a GitHub-hosted Mac.
