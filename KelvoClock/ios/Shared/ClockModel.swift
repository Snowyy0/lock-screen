import SwiftUI

enum Face: String, CaseIterable, Identifiable { case fine, bold; var id: String { rawValue }; var title: String { rawValue.capitalized } }
enum Look: String, CaseIterable, Identifiable {
    case day = "Day", night = "Night", auto = "Auto"
    var id: String { rawValue }
    var phrase: String { switch self { case .day: "by day"; case .night: "by night"; case .auto: "in step with iOS" } }
}
enum DialSize: String, CaseIterable, Identifiable {
    case compact = "Compact", classic = "Classic", large = "Large"
    var id: String { rawValue }
    /// Minute-track diameter as a share of the short side. Phones are narrow, so these run larger than on a desktop.
    var fraction: Double { switch self { case .compact: 0.62; case .classic: 0.88; case .large: 0.95 } }
}
enum Movement: String, CaseIterable, Identifiable {
    case quartz = "Quartz", mechanical = "Mechanical", smooth = "Smooth"
    var id: String { rawValue }
    var phrase: String {
        switch self {
        case .quartz: "ticks once a second"
        case .mechanical: "beats eight times a second"
        case .smooth: "glides without a beat"
        }
    }
    func snap(_ s: Double) -> Double {
        switch self { case .quartz: floor(s + 0.002); case .mechanical: floor(s * 8 + 0.02) / 8; case .smooth: s }
    }
}

extension Color {
    init(hex: UInt32) { self.init(.sRGB, red: Double(hex >> 16 & 255) / 255, green: Double(hex >> 8 & 255) / 255, blue: Double(hex & 255) / 255) }
}

// Keep these two lists in step with windows/Settings.cs
struct DialColor: Identifiable, Hashable {
    let name: String, hex: UInt32, lightPrint: Bool
    var id: String { name }
    var back: Color { Color(hex: hex) }
    var print: Color { lightPrint ? Color(hex: 0xF4F5F7) : Color(hex: 0x080809) }
    static let all: [DialColor] = [
        .init(name: "White", hex: 0xFDFDFD, lightPrint: false), .init(name: "Ivory", hex: 0xF3EBDB, lightPrint: false),
        .init(name: "Sand", hex: 0xDCC7A3, lightPrint: false), .init(name: "Coral", hex: 0xF0A48E, lightPrint: false),
        .init(name: "Blush", hex: 0xEBC9CC, lightPrint: false), .init(name: "Mint", hex: 0xBFE3D3, lightPrint: false),
        .init(name: "Glacier", hex: 0xBFD3DF, lightPrint: false), .init(name: "Lagoon", hex: 0x1F8F9A, lightPrint: true),
        .init(name: "Navy", hex: 0x14284B, lightPrint: true), .init(name: "Forest", hex: 0x17402F, lightPrint: true),
        .init(name: "Graphite", hex: 0x3B4046, lightPrint: true), .init(name: "Black", hex: 0x0D0E10, lightPrint: true)]
    static func named(_ n: String) -> DialColor { all.first { $0.name == n } ?? all[0] }
}
struct Lume: Identifiable, Hashable {
    let name: String, hex: UInt32
    var id: String { name }
    var color: Color { Color(hex: hex) }
    static let all: [Lume] = [
        .init(name: "Ice", hex: 0x7FE3FF), .init(name: "Aqua", hex: 0x35F0D0), .init(name: "Green", hex: 0x7CFF8A),
        .init(name: "Lime", hex: 0xC6FF4D), .init(name: "Amber", hex: 0xFFB23E), .init(name: "Red", hex: 0xFF4B3E),
        .init(name: "Rose", hex: 0xFF9CC2), .init(name: "Violet", hex: 0xB9A5FF), .init(name: "White", hex: 0xF4F7FA)]
    static func named(_ n: String) -> Lume { all.first { $0.name == n } ?? all[0] }
}

/// Layer geometry, written by art/generate_faces.py. Units: 1000 = minute-track radius, y up, origin = pivot.
struct FaceManifest: Decodable {
    struct Hand: Decodable { let box: [Double]; let pad: Double }
    struct Entry: Decodable { let hour, minute, second: Hand; let shadowOffset: [Double] }
    let half: Double, lightSteps: Int, faces: [String: Entry]

    static let shared: FaceManifest = {
        let b = Bundle.main
        guard let url = b.url(forResource: "faces", withExtension: "json", subdirectory: "assets") ?? b.url(forResource: "faces", withExtension: "json"),
              let data = try? Data(contentsOf: url), let m = try? JSONDecoder().decode(FaceManifest.self, from: data)
        else { fatalError("faces.json is missing from the bundle") }
        return m
    }()
}
