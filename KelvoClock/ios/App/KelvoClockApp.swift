import SwiftUI
import ImageIO

@main struct KelvoClockApp: App { var body: some Scene { WindowGroup { ClockScreen() } } }

/// Decodes each layer once at the exact size it is shown.
final class ArtStore {
    static let shared = ArtStore()
    private let cache = NSCache<NSString, UIImage>()
    func image(_ face: Face, _ layer: String, points: Double, scale: Double) -> Image {
        let px = Int((points * scale).rounded()), key = "\(face.rawValue)/\(layer)@\(px)" as NSString
        if let hit = cache.object(forKey: key) { return Image(uiImage: hit) }
        guard let url = Bundle.main.url(forResource: layer, withExtension: "png", subdirectory: "assets/\(face.rawValue)"),
              let src = CGImageSourceCreateWithURL(url as CFURL, nil),
              let cg = CGImageSourceCreateThumbnailAtIndex(src, 0, [
                kCGImageSourceCreateThumbnailFromImageAlways: true, kCGImageSourceShouldCacheImmediately: true,
                kCGImageSourceThumbnailMaxPixelSize: px] as CFDictionary)
        else { assertionFailure("missing layer \(layer)"); return Image(uiImage: UIImage()) }
        let ui = UIImage(cgImage: cg, scale: scale, orientation: .up)
        cache.setObject(ui, forKey: key)
        return Image(uiImage: ui)
    }
}

struct ClockScreen: View {
    @AppStorage("face") private var face = Face.fine
    @AppStorage("dial") private var dial = "White"
    @AppStorage("look") private var look = Look.auto
    @AppStorage("size") private var size = DialSize.classic
    @AppStorage("movement") private var movement = Movement.mechanical
    @AppStorage("lume") private var lume = "Ice"
    @AppStorage("hintSeen") private var hintSeen = false
    @Environment(\.colorScheme) private var scheme
    @Environment(\.displayScale) private var scale
    @Environment(\.scenePhase) private var phase
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @State private var open = false
    @State private var topic = Topic.face

    /// While you choose the glow the clock is shown at night, and while you choose the dial it is shown by day.
    private var night: Bool {
        if open, topic == .lume { return true }
        if open, topic == .dial { return false }
        return look == .night || (look == .auto && scheme == .dark)
    }
    private var ink: Color { night ? Color(hex: 0xD6D9DD) : DialColor.named(dial).print }

    var body: some View {
        GeometryReader { g in
            let wide = g.size.width > g.size.height
            let layout = wide ? AnyLayout(HStackLayout(spacing: 0)) : AnyLayout(VStackLayout(spacing: 0))
            layout {
                GeometryReader { room in
                    face(min(room.size.width, room.size.height)).frame(width: room.size.width, height: room.size.height)
                }
                .contentShape(Rectangle())
                .onTapGesture { hintSeen = true; withAnimation(reduceMotion ? nil : .smooth(duration: 0.45)) { open.toggle() } }
                .accessibilityElement(children: .ignore)
                .accessibilityLabel(open ? "Clock. Double tap to close settings." : "Clock. Double tap for settings.")
                .accessibilityAddTraits(.isButton)
                if open {
                    SettingsPanel(topic: $topic, face: $face, dial: $dial, look: $look, size: $size, movement: $movement, lume: $lume,
                                  ink: ink, accent: night ? Lume.named(lume).color : ink) {
                        withAnimation(reduceMotion ? nil : .smooth(duration: 0.45)) { open = false }
                    }
                    .frame(maxWidth: wide ? g.size.width * 0.5 : .infinity)
                    .transition(.opacity)
                }
            }
            .overlay(alignment: .bottom) {
                if !hintSeen { Text("Tap for settings").font(.footnote).foregroundStyle(ink.opacity(0.7)).padding(.bottom, 12).allowsHitTesting(false) }
            }
        }
        .background { (night ? Color.black : DialColor.named(dial).back).ignoresSafeArea() }
        .statusBarHidden()
        .persistentSystemOverlays(.hidden)
        .onChange(of: phase, initial: true) { _, p in UIApplication.shared.isIdleTimerDisabled = p == .active }
    }

    @ViewBuilder private func face(_ short: Double) -> some View {
        let day = Calendar.current.startOfDay(for: .now)
        switch movement {
        case .quartz: TimelineView(.periodic(from: day, by: 1)) { clock($0.date, short) }
        case .mechanical: TimelineView(.periodic(from: day, by: 0.125)) { clock($0.date, short) }
        case .smooth: TimelineView(.animation) { clock($0.date, short) }
        }
    }

    private func clock(_ now: Date, _ short: Double) -> some View {
        // Slow drift in whole pixels protects OLED screens.
        let minutes = now.timeIntervalSinceReferenceDate / 60, reach = short * 0.014
        let dx = (reach * sin(minutes * 2 * .pi / 37) * scale).rounded() / scale, dy = (reach * cos(minutes * 2 * .pi / 23) * scale).rounded() / scale
        return DialView(face: face, dial: .named(dial), lume: .named(lume), night: night, seconds: movement.snap(now.secondsSinceMidnight),
                        unit: short * size.fraction / 2000) { ArtStore.shared.image(face, $0, points: $1, scale: scale) }
            .offset(x: dx, y: dy)
    }
}

enum Topic: String { case face, dial, look, size, movement, lume }

/// The settings are one sentence on a surface the colour of the dial. Each underlined word opens its choices below.
struct SettingsPanel: View {
    @Binding var topic: Topic
    @Binding var face: Face
    @Binding var dial: String
    @Binding var look: Look
    @Binding var size: DialSize
    @Binding var movement: Movement
    @Binding var lume: String
    let ink: Color, accent: Color
    let done: () -> Void

    var body: some View {
        VStack(spacing: 20) {
            Text(sentence).font(.title2).lineSpacing(7).multilineTextAlignment(.center).foregroundStyle(ink)
                .environment(\.openURL, OpenURLAction { url in
                    if let t = Topic(rawValue: url.lastPathComponent) { topic = t }
                    return .handled
                })
            choices.frame(minHeight: 76, alignment: .top)
            Button(action: done) {
                Text("Done").fontWeight(.semibold).padding(.horizontal, 28).frame(minHeight: 44)
                    .overlay(RoundedRectangle(cornerRadius: 3).strokeBorder(ink.opacity(0.35), lineWidth: 1.5)).contentShape(Rectangle())
            }
            .buttonStyle(.plain).foregroundStyle(ink)
        }
        .padding(.horizontal, 20).padding(.bottom, 16)
    }

    private var sentence: AttributedString {
        AttributedString("A ") + word(.face, face.rawValue) + AttributedString(" face on ") + word(.dial, dial.lowercased())
            + AttributedString(", shown ") + word(.look, look.phrase) + AttributedString(" at ") + word(.size, size.rawValue.lowercased())
            + AttributedString(" size. It ") + word(.movement, movement.phrase) + AttributedString(" and glows ") + word(.lume, lume.lowercased())
            + AttributedString(" in the dark.")
    }
    private func word(_ t: Topic, _ text: String) -> AttributedString {
        var a = AttributedString(text)
        a.link = URL(string: "kelvo:///" + t.rawValue)
        a.swiftUI.foregroundColor = accent
        a.swiftUI.font = .title2.weight(.semibold)
        a.swiftUI.underlineStyle = Text.LineStyle(pattern: t == topic ? .solid : .dot, color: ink)
        return a
    }

    @ViewBuilder private var choices: some View {
        switch topic {
        case .face: words(Face.allCases.map { ($0, $0.rawValue) }, $face)
        case .look: words(Look.allCases.map { ($0, $0.phrase) }, $look)
        case .size: words(DialSize.allCases.map { ($0, $0.rawValue) }, $size)
        case .movement: words(Movement.allCases.map { ($0, $0.phrase) }, $movement)
        case .dial: markers(DialColor.all.map { ($0.name, $0.back) }, $dial)
        case .lume: markers(Lume.all.map { ($0.name, $0.color) }, $lume)
        }
    }
    /// The dial's own triangle points at the current choice.
    private func pointer(_ on: Bool) -> some View {
        Path { p in p.addLines([.zero, CGPoint(x: 12, y: 0), CGPoint(x: 6, y: 10)]); p.closeSubpath() }.fill(ink).frame(width: 12, height: 10).opacity(on ? 1 : 0)
    }
    private func words<T: Hashable>(_ items: [(T, String)], _ value: Binding<T>) -> some View {
        HStack(alignment: .top, spacing: 0) {
            ForEach(items, id: \.0) { item, label in
                let on = value.wrappedValue == item
                Button { value.wrappedValue = item } label: {
                    VStack(spacing: 8) {
                        pointer(on)
                        Text(label.prefix(1).uppercased() + label.dropFirst()).font(.subheadline.weight(on ? .semibold : .regular)).multilineTextAlignment(.center)
                    }
                    .padding(.horizontal, 6).frame(maxWidth: .infinity, minHeight: 60, alignment: .top).contentShape(Rectangle())
                }
                .buttonStyle(.plain).foregroundStyle(ink.opacity(on ? 1 : 0.78)).accessibilityAddTraits(on ? .isSelected : [])
            }
        }
        .frame(maxWidth: 460)
    }
    /// Colours are shown as hour markers.
    private func markers(_ items: [(String, Color)], _ value: Binding<String>) -> some View {
        LazyVGrid(columns: [GridItem(.adaptive(minimum: 44), spacing: 0)], spacing: 6) {
            ForEach(items, id: \.0) { name, color in
                let on = value.wrappedValue == name
                Button { value.wrappedValue = name } label: {
                    VStack(spacing: 6) {
                        pointer(on)
                        RoundedRectangle(cornerRadius: 2).fill(color).strokeBorder(ink.opacity(0.35), lineWidth: 1.5).frame(width: 18, height: 34)
                    }
                    .frame(width: 44, height: 54).contentShape(Rectangle())
                }
                .buttonStyle(.plain).accessibilityLabel(name).accessibilityAddTraits(on ? .isSelected : [])
            }
        }
        .frame(maxWidth: 540)
    }
}
