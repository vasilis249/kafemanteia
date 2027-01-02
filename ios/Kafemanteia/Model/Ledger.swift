import Foundation

enum Item: String, CaseIterable, Codable, Identifiable {
    var id: String { rawValue }
    case single = "com.kafemanteia.reading.single", lifetime = "com.kafemanteia.reading.lifetime" // the same in App Store Connect
}

/// What this phone may still read. Apple can report the same purchase more than once; it must count once.
struct Ledger: Codable, Equatable {
    private(set) var credits = 0
    private(set) var granted: Set<String> = [], takenBack: Set<String> = []
    var lifetime = false

    /// A single reading that Apple confirmed, or gave back the money for.
    mutating func single(_ purchase: String, refunded: Bool) {
        if refunded {
            guard takenBack.insert(purchase).inserted else { return }
            if granted.contains(purchase) { credits = max(0, credits - 1) } else { granted.insert(purchase) }
        } else if granted.insert(purchase).inserted { credits += 1 }
    }

    enum Pays { case lifetime, free, credit }
    func pays(freeUsed: Bool) -> Pays? { lifetime ? .lifetime : !freeUsed ? .free : credits > 0 ? .credit : nil }
    mutating func spend() { credits = max(0, credits - 1) }
}
