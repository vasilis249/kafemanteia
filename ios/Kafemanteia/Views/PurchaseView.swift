import SwiftUI

/// Two boxes, then a last look with the only Cancel button, then Apple's own payment sheet.
struct PurchaseView: View {
    enum Step { case ask, check, paying, bought, waiting, cancelled, failed }
    let item: Item
    @EnvironmentObject private var wallet: Wallet
    @Environment(\.dismiss) private var dismiss
    @AppStorage("terms") private var accepted = ""
    @State var step = Step.ask // a test opens it at the confirm screen
    @State private var adult = false
    @State private var waiver = false
    @State private var locked = true
    @State private var terms = false
    private var adultWords: String { L("I am 18 or older and I accept the Terms of Use. I understand that readings are for entertainment only.") }
    private var waiverWords: String { L("I expressly ask for access right away, and I accept that I then lose my 14-day right to cancel, and with it a refund for a change of mind.") }
    private var noRefunds: String { L("Once you buy, you cannot cancel, and you do not get your money back if you change your mind.") }
    private var exception: String { L("The only exceptions are rights that the law does not let you give up, for example if what you bought does not work, and refunds that Apple gives under its own rules.") }

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 14) {
                Title(Self.name(item))
                if let product = wallet.products[item] {
                    Text(product.displayPrice).font(.system(.largeTitle, design: .serif, weight: .semibold)).accessibilityIdentifier("price")
                    Text(item == .lifetime ? L("Paid once. Includes every reading for as long as we run the app.") : L("For one cup reading.")).font(.callout)
                    content
                } else if wallet.shopClosed { Problem(L("The App Store is not answering. Nothing was bought. Try again later.")) } else { ProgressView().frame(maxWidth: .infinity) }
            }.padding(22).frame(maxWidth: 560, alignment: .leading).frame(maxWidth: .infinity)
        }
        .background(Color.white)
        .safeAreaInset(edge: .bottom) { buttons.padding(.horizontal, 22).padding(.vertical, 12).frame(maxWidth: 560).frame(maxWidth: .infinity).background(Color.white) } // both choices always in view
        .interactiveDismissDisabled(step == .paying)
        .sheet(isPresented: $terms) { NavigationStack { LegalView(legal: Content.all.terms).toolbar { Button(L("Close")) { terms = false } } } }
        .task { await wallet.open() }
    }

    static func name(_ item: Item) -> String { item == .lifetime ? L("Lifetime readings") : L("One reading") }

    @ViewBuilder private var content: some View {
        switch step {
        case .ask:
            Tick(on: $adult, id: "adult") { Text(adultWords) }
            Button(L("Read the Terms of Use")) { terms = true }.font(.callout)
            Tick(on: $waiver, id: "waiver") { Text(waiverWords) }
        case .check, .paying:
            Title(L("Do you want to go ahead?"), .title3)
            VStack(alignment: .leading, spacing: 6) {
                Text(L("No refunds.")).font(.title3.bold()).foregroundStyle(Color.cupRed)
                Text(noRefunds).font(.callout.weight(.medium))
                Text(exception).font(.footnote).foregroundStyle(.secondary)
            }.frame(maxWidth: .infinity, alignment: .leading).padding(14).overlay(RoundedRectangle(cornerRadius: 12).strokeBorder(Color.cupRed, lineWidth: 2.5)).accessibilityElement(children: .combine).accessibilityIdentifier("norefunds")
            Text(L("Nothing has been bought yet. If you confirm, access starts at once.")).font(.callout)
        case .bought: Label(L("Your purchase is complete. Keep this confirmation: it also records what you agreed to."), systemImage: "checkmark.circle.fill").accessibilityIdentifier("bought")
        case .waiting: Text(L("Your purchase is waiting for approval. The reading is added when it is approved."))
        case .cancelled: Text(L("Cancelled. Nothing was bought.")).accessibilityIdentifier("cancelled")
        case .failed: Problem(L("The purchase did not go through. If you were charged, the reading is added by itself. You can also use “Restore purchases”."))
        }
    }

    @ViewBuilder private var buttons: some View {
        HStack(spacing: 10) {
            switch step {
            case .ask:
                Button(L("Go back")) { dismiss() }.buttonStyle(Wide(filled: false, tall: true))
                Button(L("Continue")) {
                    step = .check; locked = true
                    Task { try? await Task.sleep(for: .seconds(0.6)); locked = false } // a double tap must not confirm
                }.buttonStyle(Wide(tall: true)).disabled(!(adult && waiver) || wallet.products[item] == nil).accessibilityIdentifier("continue")
            case .check:
                Button(L("Cancel")) { step = .cancelled }.buttonStyle(Wide(filled: false, tall: true)).accessibilityIdentifier("cancel")
                Button(L("Confirm purchase")) { Task { await pay() } }.buttonStyle(Wide(tall: true)).disabled(locked).accessibilityIdentifier("confirm")
            case .paying: ProgressView().frame(maxWidth: .infinity, minHeight: 50)
            case .bought:
                if let receipt = wallet.receipts.first { ShareLink(item: Self.proof(receipt)) { Text(L("Save the confirmation")) }.buttonStyle(Wide(filled: false, tall: true)) }
                Button(L("Close")) { dismiss() }.buttonStyle(Wide(tall: true)).accessibilityIdentifier("close")
            case .waiting, .cancelled, .failed: Button(L("Close")) { dismiss() }.buttonStyle(Wide(tall: true)).accessibilityIdentifier("close")
            }
        }.fixedSize(horizontal: false, vertical: true)
    }

    private func pay() async {
        step = .paying
        switch await wallet.buy(item, agreed: [adultWords, waiverWords, "\(L("No refunds.")) \(noRefunds) \(exception)"]) {
        case .bought: accepted = Content.all.terms_date; step = .bought
        case .waiting: accepted = Content.all.terms_date; step = .waiting
        case .cancelled: step = .cancelled
        case .failed: step = .failed
        }
    }

    /// The confirmation that the buyer keeps: what was bought, and the exact words that were agreed to.
    static func proof(_ r: Wallet.Receipt) -> String {
        let o = Content.all.owner, blank = L("[not filled in yet]"), seller = [o.name, o.address, o.country, o.email].map { $0.isEmpty ? blank : $0 }
        return ([L("Confirmation of purchase"), "", "\(L("Date")): \(r.date.formatted(.iso8601))", "\(L("Bought")): \(name(r.item))", "\(L("Price")): \(r.price)", "\(L("Seller")): \(seller.joined(separator: ", "))", "", L("You agreed to this:")]
            + r.agreed.map { "- " + $0 } + ["\(L("Terms of Use")): \(r.terms)"]).joined(separator: "\n")
    }
}
