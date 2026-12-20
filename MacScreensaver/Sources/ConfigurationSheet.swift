import AppKit
import ScreenSaver

/// Preferences persisted with ScreenSaverDefaults (module-scoped, not global app prefs).
struct WatchPreferences: Equatable {
    var tickingSecondHand = false
    var backgroundBrightness = 1.0       // 0.4 ... 1.4
    var watchHeightFraction = 0.78       // 0.60 ... 0.85 of the short screen side

    static let defaults = WatchPreferences()

    private static var store: ScreenSaverDefaults? {
        let id = Bundle(for: LuxuryWatchScreenSaverView.self).bundleIdentifier ?? "com.luxurywatch.screensaver"
        return ScreenSaverDefaults(forModuleWithName: id)
    }

    static func load() -> WatchPreferences {
        var p = WatchPreferences()
        guard let s = store else { return p }
        s.register(defaults: ["ticking": false, "brightness": 1.0, "fraction": 0.78])
        p.tickingSecondHand = s.bool(forKey: "ticking")
        p.backgroundBrightness = min(max(s.double(forKey: "brightness"), 0.4), 1.4)
        p.watchHeightFraction = min(max(s.double(forKey: "fraction"), 0.60), 0.85)
        return p
    }

    func save() {
        guard let s = WatchPreferences.store else { return }
        s.set(tickingSecondHand, forKey: "ticking")
        s.set(backgroundBrightness, forKey: "brightness")
        s.set(watchHeightFraction, forKey: "fraction")
        s.synchronize()
    }
}

/// Native configuration sheet shown from System Settings → Screen Saver → Options…
final class ConfigurationSheet: NSObject {
    private static var current: ConfigurationSheet?

    private let window: NSWindow
    private let preview: LuxuryWatchScreenSaverView?
    private var timer: Timer?
    private let original = WatchPreferences.load()
    private var prefs = WatchPreferences.load()
    private let tickBox = NSButton(checkboxWithTitle: "Ticking second hand (one step per second)", target: nil, action: nil)
    private let brightness = NSSlider(value: 1, minValue: 0.4, maxValue: 1.4, target: nil, action: nil)
    private let scale = NSSlider(value: 0.78, minValue: 0.60, maxValue: 0.85, target: nil, action: nil)

    static func makeWindow() -> NSWindow? {
        let s = ConfigurationSheet()
        current = s                          // keep alive while the sheet is open
        return s.window
    }

    private override init() {
        window = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 440, height: 440),
                          styleMask: [.titled], backing: .buffered, defer: false)
        window.title = "Luxury Watch"
        window.appearance = NSAppearance(named: .darkAqua)
        preview = LuxuryWatchScreenSaverView(frame: NSRect(x: 20, y: 240, width: 400, height: 180), isPreview: true)
        super.init()
        build()
    }

    private func label(_ text: String, y: CGFloat) -> NSTextField {
        let l = NSTextField(labelWithString: text)
        l.frame = NSRect(x: 20, y: y, width: 400, height: 17)
        l.font = .systemFont(ofSize: 12, weight: .medium)
        return l
    }

    private func build() {
        let v = window.contentView!
        if let p = preview {
            p.wantsLayer = true
            p.layer?.cornerRadius = 8
            p.layer?.masksToBounds = true
            v.addSubview(p)
            p.startAnimation()
            timer = Timer.scheduledTimer(withTimeInterval: 1.0 / 30.0, repeats: true) { [weak p] _ in p?.animateOneFrame() }
        }
        tickBox.frame = NSRect(x: 20, y: 200, width: 400, height: 20)
        tickBox.target = self; tickBox.action = #selector(changed)
        v.addSubview(tickBox)

        v.addSubview(label("Background brightness", y: 168))
        brightness.frame = NSRect(x: 20, y: 144, width: 400, height: 22)
        brightness.target = self; brightness.action = #selector(changed)
        v.addSubview(brightness)

        v.addSubview(label("Watch size", y: 112))
        scale.frame = NSRect(x: 20, y: 88, width: 400, height: 22)
        scale.target = self; scale.action = #selector(changed)
        v.addSubview(scale)

        let restore = NSButton(title: "Restore Defaults", target: self, action: #selector(restore))
        restore.frame = NSRect(x: 20, y: 24, width: 130, height: 30)
        let cancel = NSButton(title: "Cancel", target: self, action: #selector(cancel))
        cancel.frame = NSRect(x: 250, y: 24, width: 80, height: 30)
        cancel.keyEquivalent = "\u{1b}"
        let done = NSButton(title: "Done", target: self, action: #selector(done))
        done.frame = NSRect(x: 340, y: 24, width: 80, height: 30)
        done.keyEquivalent = "\r"
        [restore, cancel, done].forEach { v.addSubview($0) }
        sync(from: prefs)
    }

    private func sync(from p: WatchPreferences) {
        tickBox.state = p.tickingSecondHand ? .on : .off
        brightness.doubleValue = p.backgroundBrightness
        scale.doubleValue = p.watchHeightFraction
    }

    @objc private func changed() {
        prefs.tickingSecondHand = tickBox.state == .on
        prefs.backgroundBrightness = brightness.doubleValue
        prefs.watchHeightFraction = scale.doubleValue
        prefs.save()                      // live-preview reads the same defaults
        preview?.reloadPreferences()
    }

    @objc private func restore() {
        prefs = WatchPreferences.defaults
        sync(from: prefs)
        changed()
    }

    @objc private func cancel() { original.save(); close() }
    @objc private func done() { changed(); close() }

    private func close() {
        timer?.invalidate(); timer = nil
        preview?.stopAnimation()
        if let parent = window.sheetParent { parent.endSheet(window) } else { window.close() }
        ConfigurationSheet.current = nil
    }
}
