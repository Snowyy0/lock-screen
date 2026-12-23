import SwiftUI

/// Stacks the pre-rendered layers. The app and the widgets share it and differ only in where images come from.
struct DialView: View {
    let face: Face, dial: DialColor, lume: Lume
    let night: Bool
    let seconds: Double                     // seconds since midnight, already snapped to the movement
    var showSeconds = true
    let unit: Double                        // points per dial unit
    /// (layer name, longest side in points) -> image
    let image: (String, Double) -> Image

    var body: some View {
        let m = FaceManifest.shared, f = m.faces[face.rawValue]!, side = 2 * m.half * unit
        ZStack {
            image("print", side).renderingMode(.template).resizable().frame(width: side, height: side)
                .foregroundStyle(night ? Color(hex: 0x4A4D52) : dial.print)
            if !night { image("relief", side).resizable().frame(width: side, height: side) }
            image(night ? "markers_night" : "markers", side).resizable().frame(width: side, height: side)
            if night {
                image("markers_lume", side).renderingMode(.template).resizable().frame(width: side, height: side).foregroundStyle(lume.color)
            }
            hand("hour", f.hour, seconds / 43200 * 360, f)
            hand("minute", f.minute, seconds / 3600 * 360, f)
            if showSeconds { hand("second", f.second, seconds / 60 * 360, f) }
        }
        .frame(width: side, height: side)
    }

    @ViewBuilder private func hand(_ kind: String, _ h: FaceManifest.Hand, _ degrees: Double, _ f: FaceManifest.Entry) -> some View {
        let angle = degrees.truncatingRemainder(dividingBy: 360)
        if night {
            piece(kind + "_night", h, pad: 0, angle)
            piece(kind + "_lume", h, pad: h.pad, angle, tint: lume.color)
        } else {
            // The shadow offset is applied after the rotation, so it always falls the same way.
            piece(kind + "_shadow", h, pad: h.pad, angle).offset(x: f.shadowOffset[0] * unit, y: f.shadowOffset[1] * unit)
            // Steel is rendered under 36 light directions; blend the two nearest so reflections stay put as the hand turns.
            let steps = FaceManifest.shared.lightSteps, p = angle / 360 * Double(steps), i = Int(p)
            piece(String(format: "%@_%02d", kind, i % steps), h, pad: 0, angle)
            piece(String(format: "%@_%02d", kind, (i + 1) % steps), h, pad: 0, angle).opacity(p - Double(i))
        }
    }

    @ViewBuilder private func piece(_ name: String, _ h: FaceManifest.Hand, pad: Double, _ angle: Double, tint: Color? = nil) -> some View {
        let w = (h.box[2] - h.box[0] + 2 * pad) * unit, t = (h.box[3] - h.box[1] + 2 * pad) * unit
        let img = image(name, max(w, t))
        Group {
            if let tint { img.renderingMode(.template).resizable().frame(width: w, height: t).foregroundStyle(tint) }
            else { img.resizable().frame(width: w, height: t) }
        }
        .offset(x: (h.box[0] + h.box[2]) / 2 * unit, y: -(h.box[1] + h.box[3]) / 2 * unit)
        .rotationEffect(.degrees(angle))    // about the pivot, because offset leaves the layout centre in place
    }
}

extension Date {
    var secondsSinceMidnight: Double {
        let c = Calendar.current.dateComponents([.hour, .minute, .second, .nanosecond], from: self)
        return Double(c.hour! * 3600 + c.minute! * 60 + c.second!) + Double(c.nanosecond!) / 1e9
    }
}
