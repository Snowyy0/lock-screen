import Foundation

/// Hand angles in degrees, measured clockwise from 12 o'clock.
struct HandAngles: Equatable {
    var hour: Double
    var minute: Double
    var second: Double
}

/// Derives hand positions from the real system clock. Nothing is accumulated between
/// frames, so frame rate, sleep/wake, DST and time-zone changes can never cause drift.
final class ClockController {
    /// false = continuous sweep, true = traditional one-second tick.
    var tickingSecondHand = false

    private let calendar = Calendar.autoupdatingCurrent   // follows time-zone changes

    func angles(at date: Date = Date()) -> HandAngles {
        let c = calendar.dateComponents([.hour, .minute, .second, .nanosecond], from: date)
        let seconds = Double(c.second ?? 0) + Double(c.nanosecond ?? 0) / 1_000_000_000.0
        return ClockController.angles(hour: c.hour ?? 0, minute: c.minute ?? 0, seconds: seconds,
                                      ticking: tickingSecondHand)
    }

    /// Pure function (unit-testable). `seconds` may carry a fractional part.
    static func angles(hour: Int, minute: Int, seconds: Double, ticking: Bool) -> HandAngles {
        let m = Double(minute)
        let h = Double(hour % 12)
        let hourAngle   = (h + m / 60.0 + seconds / 3600.0) * 30.0
        let minuteAngle = (m + seconds / 60.0) * 6.0
        var secondAngle = seconds * 6.0
        if ticking {
            let whole = seconds.rounded(.down)
            let f = seconds - whole
            // quartz-style jump with a tiny damped overshoot
            secondAngle = whole * 6.0 + 0.9 * exp(-f * 28.0) * cos(f * 60.0)
        }
        return HandAngles(hour: hourAngle, minute: minuteAngle, second: secondAngle)
    }
}
