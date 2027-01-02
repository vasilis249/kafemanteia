import XCTest
@testable import Kafemanteia

final class KafemanteiaTests: XCTestCase {
    private struct Expected: Decodable {
        struct Quality: Decodable { let light, sharpness, coffee: Double }
        struct One: Decodable { let x, y, side, likeness: Double; let flip: Bool; let names: [String]; let zone: String; let clock: Int? }
        let quality: Quality, chosen, asked: [One]
    }
    private func net() throws -> See.Net { try See.Net(bytes: Bundle.main.contents("net", "bin"), about: Bundle.main.contents("net", "json")) }
    private func shape(_ symbol: String, _ zone: String = "walls", _ clock: Int? = 9, id: String = "s1") -> Shape { Shape(id: id, symbol: symbol, zone: zone, clock: clock, size: "medium", confidence: 0.6, attributes: []) }

    /// expected.json was written by scan/see.js, the scanner of the web page.
    func testSeesTheSameAsTheWebPage() throws {
        let bundle = Bundle(for: Self.self), want = try JSONDecoder().decode(Expected.self, from: bundle.contents("expected", "json"))
        let drawn = try XCTUnwrap(UIImage(data: bundle.contents("drawn", "png"))?.cgImage), rgba = try XCTUnwrap(Photo.pixels(drawn, width: See.size, height: See.size, k: 1))
        let q = See.quality(rgba)
        XCTAssertEqual(q.light, want.quality.light, accuracy: 1); XCTAssertEqual(q.sharpness, want.quality.sharpness, accuracy: 0.5); XCTAssertEqual(q.coffee, want.quality.coffee, accuracy: 0.005)
        let net = try net(), map = See.groundMap(rgba), soft = See.softened(map), start = Date()
        let chosen = See.choose(net, soft, See.scan(net, soft), 0.35, 8)
        print("SECONDS per cup", Date().timeIntervalSince(start))
        for (got, want) in [(chosen, want.chosen), (See.wonder(net, map, soft, chosen, 5), want.asked)] {
            XCTAssertEqual(got.map { $0.candidates.map(\.symbol) }, want.map(\.names))
            XCTAssertEqual(got.map { See.place($0.x, $0.y, 180) }, want.map { Place(zone: $0.zone, clock: $0.clock) })
            for (g, w) in zip(got, want) { XCTAssertEqual(g.likeness, w.likeness, accuracy: 0.01); XCTAssertEqual(g.x, w.x, accuracy: 1); XCTAssertEqual(g.flip, w.flip) }
        }
    }

    func testReadsTheExampleCupFromThePhoto() throws {
        let photo = try XCTUnwrap(UIImage(named: "Cup").flatMap(Photo.upright)), cg = try XCTUnwrap(photo.cgImage), circle = Photo.findCup(cg)
        XCTAssertGreaterThan(circle.sure, 0.5); XCTAssertEqual(circle.x, 573, accuracy: 30); XCTAssertEqual(circle.r, 315, accuracy: 45)
        let rgba = try XCTUnwrap(Photo.cup(cg, circle)), net = try net(), soft = See.softened(See.groundMap(rgba))
        XCTAssertNil(See.problem(rgba, try Teller().limits))
        XCTAssertFalse(See.choose(net, soft, See.scan(net, soft), 0.35, 8).isEmpty)
    }

    func testBadPhotosAreTurnedAway() throws {
        let limits = try Teller().limits, n = See.size * See.size
        XCTAssertEqual(See.problem([UInt8](repeating: 20, count: n * 4), limits), .dark)
        XCTAssertEqual(See.problem([UInt8](repeating: 240, count: n * 4), limits), .nothing)
        XCTAssertNil(Photo.upright(UIGraphicsImageRenderer(size: CGSize(width: 50, height: 50)).image { _ in }))
    }

    func testTheRulesRunInBothLanguages() throws {
        let teller = try Teller(), shapes = [shape("bird"), shape("ring", "bottom", nil, id: "s2"), shape("snake", "rim", 2, id: "s3"), shape("unclear", id: "s4")]
        for (language, word) in [(Language.el, "παιδί μου"), (.en, "my dear")] {
            let t = try teller.tell(shapes, language)
            XCTAssertEqual(t.used.count, 3); XCTAssertEqual(t.outcome["s4"], "unclear"); XCTAssertFalse(t.note.isEmpty)
            XCTAssertTrue(t.paragraphs.joined().contains(word), t.paragraphs.joined())
            XCTAssertTrue(t.used.allSatisfy { !$0.meanings.isEmpty && $0.meanings.allSatisfy { $0.url.hasPrefix("http") } })
            XCTAssertTrue(try teller.tell([shape("unclear")], language).used.isEmpty)
        }
    }

    func testEachPurchaseCountsOnce() {
        var l = Ledger()
        XCTAssertEqual(l.pays(freeUsed: false), .free); XCTAssertNil(l.pays(freeUsed: true))
        l.single("1", refunded: false); l.single("1", refunded: false); l.single("2", refunded: false)
        XCTAssertEqual(l.credits, 2)
        l.single("1", refunded: true); l.single("1", refunded: true); l.single("1", refunded: false)
        XCTAssertEqual(l.credits, 1)
        l.single("3", refunded: true); l.single("3", refunded: false)
        XCTAssertEqual(l.credits, 1)
        XCTAssertEqual(l.pays(freeUsed: false), .free); XCTAssertEqual(l.pays(freeUsed: true), .credit)
        l.spend(); l.spend(); XCTAssertNil(l.pays(freeUsed: true))
        l.lifetime = true; XCTAssertEqual(l.pays(freeUsed: false), .lifetime)
    }

    func testThePhoneRemembers() {
        XCTAssertTrue(Keychain.write(Data([7]), .probe)); XCTAssertTrue(Keychain.write(Data([8]), .probe)); XCTAssertEqual(Keychain.read(.probe), Data([8]))
    }

    func testTheTextsOpen() {
        XCTAssertGreaterThan(Content.all.terms.blocks.count, 20); XCTAssertGreaterThan(Content.all.privacy.blocks.count, 15)
    }
}
