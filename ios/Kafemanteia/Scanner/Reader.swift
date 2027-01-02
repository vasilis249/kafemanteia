import SwiftUI

/// One cup, from the photo to the reading, and the corrections after it.
@MainActor
final class Reader: ObservableObject {
    enum Step { case start, aim, wait, result }
    struct Mark: Identifiable {
        let id: Int; let spot: Spot, place: Place
        var symbol: String, byHand = false, asked = false
        var key: String { "s\(id)" }
    }
    nonisolated private static let limit = 0.35, most = 8, ask = 5 // below the limit the app asks instead of naming
    static let unclear = "unclear"

    @Published private(set) var step = Step.start
    @Published private(set) var photo: UIImage?
    @Published var circle = Circle(x: 0, y: 0, r: 1, sure: 0)
    @Published var handle = 180.0
    @Published private(set) var progress = 0.0
    @Published private(set) var cup: UIImage?
    @Published private(set) var marks: [Mark] = []
    @Published private(set) var telling: Telling?
    @Published var problem: String?
    @Published private(set) var looking = false // at a spot the person tapped
    @Published private(set) var charged = false
    private(set) var spoken: Language?
    private var soft: See.Soft = [:], reading = UUID(), date = Date()
    private let wallet: Wallet, shelf: Shelf

    init(wallet: Wallet, shelf: Shelf) { self.wallet = wallet; self.shelf = shelf }

    /// Loaded once, away from the screen.
    nonisolated private static let net = Task.detached(priority: .userInitiated) { try See.Net(bytes: Bundle.main.contents("net", "bin"), about: Bundle.main.contents("net", "json")) }
    private(set) lazy var teller = try? Teller()

    // MARK: the photo and the circle

    func open(_ image: UIImage?, handle: Double = 180) {
        problem = nil
        guard let image else { problem = L("I couldn't open this photo. Try another one."); return }
        guard let ready = Photo.upright(image), let cg = ready.cgImage else { problem = L("The photo is too small to make out shapes. Take a larger one."); return }
        photo = ready; self.handle = handle
        let found = Photo.findCup(cg)
        circle = found
        problem = found.sure > 0 ? nil : L("I couldn't find the rim. Place the circle on it yourself.")
        step = .aim
    }

    func again() { step = .start; photo = nil; cup = nil; marks = []; telling = nil; soft = [:]; problem = nil }

    // MARK: reading it

    func read() async {
        guard step == .aim, let cg = photo?.cgImage, let teller else { problem = L("Something went wrong and I didn't finish. Try again."); return }
        problem = nil; progress = 0; step = .wait
        let circle = self.circle, limits = teller.limits
        enum Seen { case bad(PhotoProblem), good(UIImage?, See.Soft, [Spot], [Spot]) }
        let seen = await Task.detached(priority: .userInitiated) { [weak self] () -> Seen? in
            guard let net = try? await Self.net.value, let rgba = Photo.cup(cg, circle) else { return nil }
            if let bad = See.problem(rgba, limits) { return .bad(bad) }
            let map = See.groundMap(rgba), soft = See.softened(map)
            let found = See.scan(net, soft) { part in Task { @MainActor in self?.progress = max(self?.progress ?? 0, part * 0.85) } }
            let chosen = See.choose(net, soft, found, Self.limit, Self.most)
            return .good(Photo.image(rgba, See.size, See.size), soft, chosen, See.wonder(net, map, soft, chosen, max(0, Self.ask - chosen.count)))
        }.value
        switch seen {
        case nil: step = .aim; problem = L("Something went wrong and I didn't finish. Try again.")
        case .bad(let why): step = .aim; problem = Self.explain(why)
        case .good(let picture, let soft, let chosen, let asked):
            cup = picture; self.soft = soft; reading = UUID(); date = Date(); charged = false
            marks = []
            for s in chosen { add(s, s.candidates[0].symbol) }
            for s in asked { add(s, Self.unclear) }
            tell(); step = .result
        }
    }

    private static func explain(_ why: PhotoProblem) -> String {
        switch why {
        case .dark: return L("The photo is too dark. Go near a window and take it again.")
        case .blurry: return L("The photo is out of focus. Tap the grounds to focus and take it again.")
        case .nothing: return L("I see no coffee grounds inside the circle. Fit the circle to the rim, or take another photo.")
        }
    }

    private func add(_ s: Spot, _ symbol: String) { marks.append(Mark(id: marks.count + 1, spot: s, place: See.place(s.x, s.y, handle), symbol: symbol)) }

    /// The person settles on a name, or on none.
    func name(_ mark: Mark, _ symbol: String) {
        guard let i = marks.firstIndex(where: { $0.id == mark.id }) else { return }
        marks[i].symbol = symbol; marks[i].byHand = symbol != Self.unclear; marks[i].asked = true
        tell()
    }

    /// The person points at something in the cup. x and y in cup pixels.
    func look(x: Double, y: Double) async {
        let middle = Double(See.r + See.pad), soft = self.soft, cup = reading
        guard !looking, !soft.isEmpty, hypot(x - middle, y - middle) < Double(See.r) * 0.95 else { return }
        looking = true; defer { looking = false }
        let best = await Task.detached(priority: .userInitiated) { () -> Spot? in
            guard let net = try? await Self.net.value else { return nil }
            return See.sides.flatMap { side in [false, true].map { See.lookTwice(net, soft, Spot(x: x, y: y, side: side, angle: 0, flip: $0)) } }.max { $0.likeness < $1.likeness }
        }.value
        guard let best, cup == reading, step == .result else { return }
        add(best, best.likeness >= Self.limit ? best.candidates[0].symbol : Self.unclear); tell()
    }

    func tell() {
        let shapes = marks.map { m in
            Figure(id: m.key, symbol: m.symbol, zone: m.place.zone, clock: m.place.clock, size: See.sizeWord(m.spot.side), confidence: m.byHand ? 1 : m.spot.likeness, attributes: See.features(m.symbol, m.spot.angle))
        }
        spoken = Words.shared.language
        telling = try? teller?.tell(shapes, Words.shared.language)
        guard let telling, !telling.used.isEmpty else { return }
        if !charged { wallet.spend(); charged = true } // one reading for one cup, and only when something was named
        shelf.put(.init(id: reading, date: date, text: telling.paragraphs, saw: telling.used.map { .init(name: $0.name, place: $0.place) },
                        picture: shelf.keepPictures ? cup?.preparingThumbnail(of: CGSize(width: 240, height: 240))?.jpegData(compressionQuality: 0.7) : nil))
    }

    func strength(_ m: Mark) -> String {
        m.byHand ? L("you saw it") : m.symbol == Self.unclear ? L("not in the reading") : m.spot.likeness >= 0.6 ? L("a strong likeness") : m.spot.likeness >= 0.45 ? L("a likeness") : L("with some imagination")
    }
    /// Why a named mark was left out, or nil.
    func left(_ m: Mark) -> String? {
        switch telling?.outcome[m.key] {
        case "weaker": return L("Not in the reading: I keep the five strongest.")
        case "same again": return L("The same shape is already in the reading.")
        case "no meaning": return L("Not in the reading: we have no meaning for it that we tell here.")
        default: return nil
        }
    }
    func called(_ symbol: String) -> String { teller?.symbols.first { $0.id == symbol }?.text(Words.shared.language) ?? symbol }
    var everyName: [Teller.Name] { (teller?.symbols ?? []).sorted { $0.text(Words.shared.language).localizedCompare($1.text(Words.shared.language)) == .orderedAscending } }
}
