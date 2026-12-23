import WidgetKit
import SwiftUI
import AppIntents

enum FaceOption: String, AppEnum {
    case fine, bold
    static let typeDisplayRepresentation: TypeDisplayRepresentation = "Face"
    static let caseDisplayRepresentations: [FaceOption: DisplayRepresentation] = [.fine: "Fine", .bold: "Bold"]
}
enum DialOption: String, AppEnum {
    case White, Ivory, Sand, Coral, Blush, Mint, Glacier, Lagoon, Navy, Forest, Graphite, Black
    static let typeDisplayRepresentation: TypeDisplayRepresentation = "Dial"
    static let caseDisplayRepresentations: [DialOption: DisplayRepresentation] = [
        .White: "White", .Ivory: "Ivory", .Sand: "Sand", .Coral: "Coral", .Blush: "Blush", .Mint: "Mint",
        .Glacier: "Glacier", .Lagoon: "Lagoon", .Navy: "Navy", .Forest: "Forest", .Graphite: "Graphite", .Black: "Black"]
}
struct ClockIntent: WidgetConfigurationIntent {
    static let title: LocalizedStringResource = "Clock"
    @Parameter(title: "Face", default: .fine) var face: FaceOption
    @Parameter(title: "Dial", default: .White) var dial: DialOption
    @Parameter(title: "Glow in dark mode", default: true) var glow: Bool
}

struct ClockEntry: TimelineEntry { let date: Date; let intent: ClockIntent }

/// iOS redraws widgets from a schedule, so widgets show hours and minutes only.
struct ClockProvider: AppIntentTimelineProvider {
    func placeholder(in context: Context) -> ClockEntry { .init(date: .now, intent: .init()) }
    func snapshot(for intent: ClockIntent, in context: Context) async -> ClockEntry { .init(date: .now, intent: intent) }
    func timeline(for intent: ClockIntent, in context: Context) async -> Timeline<ClockEntry> {
        let start = Calendar.current.dateInterval(of: .minute, for: .now)?.start ?? .now
        return Timeline(entries: (0..<60).map { ClockEntry(date: start.addingTimeInterval(Double($0) * 60), intent: intent) }, policy: .atEnd)
    }
}

struct HomeClock: View {
    let entry: ClockEntry
    @Environment(\.colorScheme) private var scheme
    var body: some View {
        let night = entry.intent.glow && scheme == .dark, face = Face(rawValue: entry.intent.face.rawValue) ?? .fine, dial = DialColor.named(entry.intent.dial.rawValue)
        GeometryReader { g in
            DialView(face: face, dial: dial, lume: .named("Ice"), night: night, seconds: entry.date.secondsSinceMidnight, showSeconds: false,
                     unit: min(g.size.width, g.size.height) * 0.92 / 2000) { name, _ in Image("\(face.rawValue)-\(name)") }
                .position(x: g.size.width / 2, y: g.size.height / 2)
        }
        .containerBackground(for: .widget) { night ? Color.black : dial.back }
        .accessibilityElement(children: .ignore).accessibilityLabel(Text(entry.date, style: .time))
    }
}

/// Lock Screen version. iOS renders this slot in a single tint, so it is a simplified line drawing of the dial.
struct LockClock: View {
    let entry: ClockEntry
    var body: some View {
        Canvas { ctx, size in
            let c = CGPoint(x: size.width / 2, y: size.height / 2), r = min(size.width, size.height) / 2, s = entry.date.secondsSinceMidnight
            func bar(_ deg: Double, _ a: Double, _ b: Double, _ w: Double, cap: CGLineCap = .butt) {
                let t = deg * .pi / 180, d = CGPoint(x: sin(t), y: -cos(t)); var p = Path()
                p.move(to: CGPoint(x: c.x + d.x * a * r, y: c.y + d.y * a * r)); p.addLine(to: CGPoint(x: c.x + d.x * b * r, y: c.y + d.y * b * r))
                ctx.stroke(p, with: .color(.primary), style: StrokeStyle(lineWidth: w * r, lineCap: cap))
            }
            for h in 1..<12 { bar(Double(h) * 30, h % 3 == 0 ? 0.70 : 0.78, 0.96, h % 3 == 0 ? 0.10 : 0.06) }
            var tri = Path(); tri.addLines([CGPoint(x: c.x - 0.13 * r, y: c.y - 0.96 * r), CGPoint(x: c.x + 0.13 * r, y: c.y - 0.96 * r), CGPoint(x: c.x, y: c.y - 0.68 * r)]); tri.closeSubpath()
            ctx.fill(tri, with: .color(.primary))
            bar(s / 43200 * 360, 0, 0.50, 0.12, cap: .round); bar(s / 3600 * 360, 0, 0.80, 0.08, cap: .round)
        }
        .containerBackground(.clear, for: .widget)
        .accessibilityLabel(Text(entry.date, style: .time))
    }
}

struct HomeWidget: Widget {
    var body: some WidgetConfiguration {
        AppIntentConfiguration(kind: "KelvoHome", intent: ClockIntent.self, provider: ClockProvider()) { HomeClock(entry: $0) }
            .configurationDisplayName("Kelvo Clock").description("The full dial, for the Home Screen and StandBy.")
            .supportedFamilies([.systemSmall, .systemLarge]).contentMarginsDisabled()
    }
}
struct LockWidget: Widget {
    var body: some WidgetConfiguration {
        AppIntentConfiguration(kind: "KelvoLock", intent: ClockIntent.self, provider: ClockProvider()) { LockClock(entry: $0) }
            .configurationDisplayName("Kelvo Clock").description("A small dial for the Lock Screen.").supportedFamilies([.accessoryCircular])
    }
}
@main struct KelvoWidgetBundle: WidgetBundle { var body: some Widget { HomeWidget(); LockWidget() } }
