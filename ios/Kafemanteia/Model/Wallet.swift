import StoreKit

/// Purchases through the App Store, and the one free reading of this phone.
@MainActor
final class Wallet: ObservableObject {
    enum Outcome { case bought, waiting, cancelled, failed }
    /// What the buyer agreed to, in the words that were on the screen.
    struct Receipt: Codable, Identifiable { let id: UUID; let date: Date; let item: Item; let price: String; let agreed: [String]; let terms: String; let waiting: Bool }

    @Published private(set) var ledger: Ledger
    @Published private(set) var freeUsed: Bool
    @Published private(set) var products: [Item: Product] = [:]
    @Published private(set) var shopClosed = false // the App Store did not answer, or does not know the products yet
    @Published private(set) var receipts: [Receipt]
    private var listening: Task<Void, Never>?
    private static let receiptKey = "receipts"

    init() {
        ledger = Keychain.read(.ledger).flatMap { try? JSONDecoder().decode(Ledger.self, from: $0) } ?? Ledger()
        freeUsed = Keychain.read(.free) != nil
        receipts = UserDefaults.standard.data(forKey: Self.receiptKey).flatMap { try? JSONDecoder().decode([Receipt].self, from: $0) } ?? []
        listening = Task { [weak self] in // purchases approved later, made on another phone, or refunded by Apple
            for await result in Transaction.updates { await self?.take(result) }
        }
        Task { await refresh(); await open() }
    }
    deinit { listening?.cancel() }

    func open() async {
        guard products.count < Item.allCases.count else { return }
        let found = (try? await Product.products(for: Item.allCases.map(\.rawValue))) ?? []
        for p in found { if let item = Item(rawValue: p.id) { products[item] = p } }
        shopClosed = products.count < Item.allCases.count
    }

    /// Asks Apple what this account owns.
    func refresh() async {
        for await result in Transaction.unfinished { await take(result) }
        for await result in Transaction.all { // single readings that Apple gave the money back for. Info.plist asks Apple to list them (iOS 18 and later)
            if case .verified(let t) = result, t.productID == Item.single.rawValue, t.revocationDate != nil { await take(result) }
        }
        var owned = false
        for await result in Transaction.currentEntitlements {
            if case .verified(let t) = result, t.productID == Item.lifetime.rawValue, t.revocationDate == nil { owned = true }
        }
        if owned != ledger.lifetime { var l = ledger; l.lifetime = owned; _ = keep(l) }
    }

    /// Returns false when the App Store could not be asked.
    func restore() async -> Bool {
        do { try await AppStore.sync(); await refresh(); return true } catch { return false }
    }

    func buy(_ item: Item, agreed: [String]) async -> Outcome {
        guard let product = products[item], writable else { return .failed }
        do {
            switch try await product.purchase() {
            case .success(let result):
                guard case .verified = result else { return .failed }
                await take(result)
                note(item, product, agreed, waiting: false)
                return .bought
            case .pending: // a parent has to approve it first
                note(item, product, agreed, waiting: true)
                return .waiting
            case .userCancelled: return .cancelled
            @unknown default: return .failed
            }
        } catch { return .failed }
    }

    /// Writes a purchase down first, and only then tells Apple that it was delivered.
    private func take(_ result: VerificationResult<Transaction>) async {
        guard case .verified(let t) = result, let item = Item(rawValue: t.productID) else { return }
        var l = ledger
        switch item {
        case .single: l.single(String(t.id), refunded: t.revocationDate != nil)
        case .lifetime: l.lifetime = t.revocationDate == nil
        }
        if l == ledger || keep(l) { await t.finish() }
    }

    private func note(_ item: Item, _ product: Product, _ agreed: [String], waiting: Bool) {
        receipts.insert(Receipt(id: UUID(), date: Date(), item: item, price: product.displayPrice, agreed: agreed, terms: Content.all.terms_date, waiting: waiting), at: 0)
        UserDefaults.standard.set(try? JSONEncoder().encode(receipts), forKey: Self.receiptKey)
    }

    private func keep(_ new: Ledger) -> Bool {
        guard let data = try? JSONEncoder().encode(new), Keychain.write(data, .ledger) else { return false }
        ledger = new; return true
    }

    /// Without a place to write, neither a free nor a paid reading can be counted.
    var writable: Bool { Keychain.write(Data([1]), .probe) }
    var canRead: Bool { ledger.pays(freeUsed: freeUsed) != nil }

    /// Counts one reading.
    func spend() {
        switch ledger.pays(freeUsed: freeUsed) {
        case .free: Keychain.write(Data([1]), .free); freeUsed = true
        case .credit: var l = ledger; l.spend(); _ = keep(l)
        case .lifetime, nil: break
        }
    }

    var balance: String {
        switch ledger.pays(freeUsed: freeUsed) {
        case .lifetime: return L("Lifetime readings are active.")
        case .free: return L("Your first reading is free.")
        case .credit: return ledger.credits == 1 ? L("You have 1 paid reading left.") : L("You have {n} paid readings left.", ["n": String(ledger.credits)])
        case nil: return L("You have used the free reading of this phone.")
        }
    }
}
