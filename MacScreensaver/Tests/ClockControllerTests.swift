import XCTest
@testable import LuxuryWatch

final class ClockControllerTests: XCTestCase {
    func a(_ h: Int, _ m: Int, _ s: Double) -> HandAngles {
        ClockController.angles(hour: h, minute: m, seconds: s, ticking: false)
    }
    func testMidnightAndNoon() {
        XCTAssertEqual(a(0, 0, 0), HandAngles(hour: 0, minute: 0, second: 0))
        XCTAssertEqual(a(12, 0, 0), HandAngles(hour: 0, minute: 0, second: 0))
    }
    func testThreeOClock() { XCTAssertEqual(a(3, 0, 0).hour, 90, accuracy: 1e-9) }
    func testTenTenThirtyFive() {
        let r = a(10, 10, 35)
        XCTAssertEqual(r.hour, (10 + 10.0 / 60 + 35.0 / 3600) * 30, accuracy: 1e-9)
        XCTAssertEqual(r.minute, (10 + 35.0 / 60) * 6, accuracy: 1e-9)
        XCTAssertEqual(r.second, 210, accuracy: 1e-9)
    }
    func testTickingIsNearWholeSecond() {
        let r = ClockController.angles(hour: 1, minute: 2, seconds: 5.6, ticking: true)
        XCTAssertEqual(r.second, 30, accuracy: 0.01)
    }
}
