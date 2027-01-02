import StoreKitTest
import XCTest

/// Goes through the app the way a customer does, with Apple's test shop. Every screen is kept as a picture.
final class KafemanteiaUITests: XCTestCase {
    private let app = XCUIApplication()
    private var shop: SKTestSession!

    override func setUpWithError() throws {
        continueAfterFailure = false
        shop = try SKTestSession(configurationFileNamed: "Products")
        shop.resetToDefaultState(); shop.clearTransactions(); shop.disableDialogs = true
        app.launchArguments = ["-fresh"]
    }

    override func tearDown() { keep(self.name.contains("Free") ? "98-end-free" : "99-end-greek") }
    private func keep(_ name: String) { let a = XCTAttachment(screenshot: XCUIScreen.main.screenshot()); a.name = name; a.lifetime = .keepAlways; add(a) }
    private func thing(_ id: String) -> XCUIElement { app.descendants(matching: .any).matching(identifier: id).firstMatch }
    private func tap(_ id: String, file: StaticString = #filePath, line: UInt = #line) {
        let e = thing(id)
        XCTAssertTrue(e.waitForExistence(timeout: 20), "no \(id)", file: file, line: line)
        // the tab bar floats over the page: what lies under it must be scrolled up first
        let floor = app.tabBars.firstMatch.exists && !thing("adult").exists ? app.tabBars.firstMatch.frame.minY - 8 : app.frame.maxY
        for _ in 0..<6 where !e.isHittable || (e.frame.maxY > floor && e.frame.minY < app.tabBars.firstMatch.frame.minY) { app.swipeUp(velocity: .slow) }
        e.tap()
    }
    private func see(_ id: String, _ seconds: Double = 20, file: StaticString = #filePath, line: UInt = #line) { XCTAssertTrue(thing(id).waitForExistence(timeout: seconds), "no \(id)", file: file, line: line) }
    private func aim() { tap("example"); see("read") }

    func testFreeReadingThenPurchase() {
        app.launch()
        see("en"); keep("01-language"); tap("en")
        see("balance"); keep("02-start")
        aim(); keep("03-aim")
        tap("read"); see("problem") // the terms come first
        tap("terms"); tap("read")
        see("reading", 120); keep("04-reading")
        app.swipeUp(); app.swipeUp(); keep("05-saw")
        for _ in 0..<4 { app.swipeDown() }
        tap("again"); aim(); tap("read") // the free reading is used: this asks for a purchase
        see("continue"); XCTAssertFalse(thing("reading").exists); XCTAssertFalse(thing("continue").isEnabled); XCTAssertFalse(thing("cancel").exists)
        keep("06-buy")
        tap("adult"); XCTAssertFalse(thing("continue").isEnabled)
        tap("waiver"); tap("continue")
        see("norefunds"); see("cancel"); sleep(1); keep("07-confirm")
        tap("cancel"); see("cancelled"); XCTAssertTrue(shop.allTransactions().isEmpty); tap("close")
        tap("read"); tap("adult"); tap("waiver"); tap("continue"); sleep(1); tap("confirm")
        see("bought", 30); keep("08-bought"); XCTAssertEqual(shop.allTransactions().count, 1); tap("close")
        tap("read"); see("reading", 120) // the paid reading
        for _ in 0..<3 { app.swipeDown() }
        tap("again"); aim(); tap("read"); see("continue") // and that was one reading, not more
    }

    func testLifetimeAndOtherScreensInGreek() {
        app.launch()
        tap("el"); see("balance"); keep("11-start-el")
        let bar = app.tabBars.buttons
        bar.element(boundBy: 1).tap(); keep("12-past-el")
        bar.element(boundBy: 2).tap(); keep("13-guide-el")
        bar.element(boundBy: 3).tap(); keep("14-more-el")
        tap("privacy"); keep("15-privacy-el"); app.navigationBars.buttons.firstMatch.tap()
        tap("prices"); see("buylifetime"); sleep(1); keep("16-prices-el")
        tap("buylifetime"); tap("adult"); tap("waiver"); tap("continue"); see("norefunds"); sleep(1); keep("17-confirm-el"); tap("confirm")
        see("bought", 30); tap("close")
        sleep(1); XCTAssertFalse(thing("buylifetime").isEnabled); keep("18-lifetime-el")
    }
}
