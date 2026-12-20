import AppKit
import MetalKit
import ScreenSaver

/// The principal class named in Info.plist (NSPrincipalClass = LuxuryWatchScreenSaverView).
@objc(LuxuryWatchScreenSaverView)
final class LuxuryWatchScreenSaverView: ScreenSaverView {
    private var metalView: MTKView?
    private var renderer: WatchRenderer?
    private var setupFailed = false

    // MARK: lifecycle
    override init?(frame: NSRect, isPreview: Bool) {
        super.init(frame: frame, isPreview: isPreview)
        commonInit()
    }

    required init?(coder: NSCoder) {
        super.init(coder: coder)
        commonInit()
    }

    private func commonInit() {
        wantsLayer = true
        animationTimeInterval = 1.0 / 30.0       // time is read from the clock, so fps never affects accuracy
        guard let device = MTLCreateSystemDefaultDevice() else { setupFailed = true; return }
        let mv = MTKView(frame: bounds, device: device)
        mv.autoresizingMask = [.width, .height]
        mv.colorPixelFormat = .bgra8Unorm
        mv.depthStencilPixelFormat = .depth32Float_stencil8
        mv.sampleCount = 4                       // 4x MSAA
        mv.clearColor = MTLClearColor(red: 0, green: 0, blue: 0, alpha: 1)
        mv.isPaused = true                       // we drive drawing from animateOneFrame
        mv.enableSetNeedsDisplay = false
        mv.framebufferOnly = true
        do {
            let r = try WatchRenderer(view: mv, bundle: Bundle(for: LuxuryWatchScreenSaverView.self))
            mv.delegate = r
            renderer = r
            metalView = mv
            addSubview(mv)
        } catch {
            NSLog("LuxuryWatch: renderer setup failed: \(error)")
            setupFailed = true
        }
    }

    override func startAnimation() {
        super.startAnimation()
        reloadPreferences()
        if !isPreview {
            DistributedNotificationCenter.default().addObserver(
                self, selector: #selector(screenSaverWillStop(_:)),
                name: Notification.Name("com.apple.screensaver.willstop"), object: nil)
        }
    }

    override func stopAnimation() {
        super.stopAnimation()
        DistributedNotificationCenter.default().removeObserver(self)
        renderer?.releaseResources()
    }

    @objc private func screenSaverWillStop(_ note: Notification) {
        stopAnimation()
        // macOS 14+ can leave the legacyScreenSaver host running after the saver ends.
        // Exiting the (sandboxed, disposable) host avoids a lingering CPU/GPU load.
        if #available(macOS 14.0, *), !isPreview { exit(0) }
    }

    override func animateOneFrame() {
        guard isAnimating, let mv = metalView, window?.isVisible ?? true else { return }
        mv.draw()
    }

    override func draw(_ rect: NSRect) {
        // Only visible if Metal is unavailable; otherwise the MTKView covers the whole view.
        NSColor(calibratedRed: 0.027, green: 0.10, blue: 0.23, alpha: 1).setFill()
        rect.fill()
        if setupFailed {
            let attrs: [NSAttributedString.Key: Any] = [.foregroundColor: NSColor.white.withAlphaComponent(0.6),
                                                        .font: NSFont.systemFont(ofSize: 13)]
            "Metal is not available on this Mac.".draw(at: NSPoint(x: 20, y: bounds.midY), withAttributes: attrs)
        }
    }

    func reloadPreferences() { renderer?.apply(WatchPreferences.load()) }

    // MARK: configuration
    override var hasConfigureSheet: Bool { true }
    override var configureSheet: NSWindow? { ConfigurationSheet.makeWindow() }
}
