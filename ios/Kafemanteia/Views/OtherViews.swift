import SwiftUI

struct PastView: View {
    @EnvironmentObject private var shelf: Shelf
    @EnvironmentObject private var words: Words
    var body: some View {
        NavigationStack {
            Group {
                if shelf.entries.isEmpty { ContentUnavailableView(L("No readings yet"), systemImage: "cup.and.saucer", description: Text(L("Your readings are kept here, on this phone only."))) }
                else {
                    List {
                        ForEach(shelf.entries) { e in
                            NavigationLink { PastReading(entry: e) } label: {
                                HStack(spacing: 12) {
                                    if let p = e.picture.flatMap(UIImage.init(data:)) { Image(uiImage: p).resizable().frame(width: 52, height: 52).clipShape(.circle).accessibilityHidden(true) }
                                    VStack(alignment: .leading, spacing: 4) { Text(e.saw.map(\.name).joined(separator: ", ")).font(.headline); Text(e.date.formatted(.dateTime.day().month(.wide).year().locale(Locale(identifier: words.language.rawValue)))).font(.footnote).foregroundStyle(.secondary) }
                                }
                            }
                        }.onDelete { at in at.map { shelf.entries[$0] }.forEach(shelf.remove) }
                    }
                }
            }.navigationTitle(L("Your past readings")).navigationBarTitleDisplayMode(.inline)
        }
    }
}

private struct PastReading: View {
    let entry: Shelf.Entry
    @EnvironmentObject private var shelf: Shelf
    @Environment(\.dismiss) private var dismiss
    var body: some View {
        Page {
            if let p = entry.picture.flatMap(UIImage.init(data:)) { Image(uiImage: p).resizable().frame(width: 160, height: 160).clipShape(.rect(cornerRadius: 14)).accessibilityLabel(L("Cup photo")) }
            ForEach(entry.text, id: \.self) { Text($0).font(.system(.body, design: .serif)).lineSpacing(5) }
            ForEach(entry.saw, id: \.self) { Text(verbatim: "\($0.name): \($0.place)").font(.footnote).foregroundStyle(.secondary) }
            Note(L("For entertainment only. No scientific basis."))
            ShareLink(item: entry.whole) { Label(L("Share"), systemImage: "square.and.arrow.up") }.buttonStyle(Wide(filled: false))
            Button(L("Delete this reading"), role: .destructive) { shelf.remove(entry); dismiss() }.frame(maxWidth: .infinity)
        }.navigationBarTitleDisplayMode(.inline)
    }
}

struct GuideView: View {
    let read: () -> Void
    var body: some View {
        Page {
            Title(L("Take a photo we can read"), .largeTitle)
            Image("Cup").resizable().scaledToFit().clipShape(.rect(cornerRadius: 18)).accessibilityLabel(L("Example: the whole cup from directly above, evenly lit, grounds in focus"))
            Text(L("Your photo should look like this. Directly above, the whole rim in view, grounds sharp and evenly lit.")).font(.callout)
            Text(L("Example image is computer-rendered.")).font(.footnote).foregroundStyle(.secondary)
            Title(L("Prepare the cup"), .title2); Steps(steps: Content.all.prepare)
            Title(L("Take the photo"), .title2); Steps(steps: Content.all.photo)
            Note(L("If a photo can’t be read, we tell you why and it doesn’t use up a reading."))
            Button(L("Read my cup"), action: read).buttonStyle(Wide())
        }
    }
}

private struct Steps: View {
    let steps: [[String]]
    var body: some View {
        VStack(alignment: .leading, spacing: 14) {
            ForEach(Array(steps.enumerated()), id: \.offset) { i, s in
                HStack(alignment: .firstTextBaseline, spacing: 12) {
                    Text(verbatim: "\(i + 1)").font(.system(.title3, design: .serif, weight: .bold)).foregroundStyle(Color.cupRed).frame(minWidth: 22)
                    Text(L(s[0])).bold() + Text(verbatim: " ") + Text(L(s[1]))
                }.accessibilityElement(children: .combine)
            }
        }
    }
}

struct MoreView: View {
    @EnvironmentObject private var words: Words
    @EnvironmentObject private var shelf: Shelf
    @State private var deleting = false
    var body: some View {
        NavigationStack {
            List {
                Section { NavigationLink(L("Prices and purchases")) { PricesView() }.accessibilityIdentifier("prices"); NavigationLink(L("About coffee reading")) { AboutView() }; NavigationLink(L("Questions and support")) { SupportView() } }
                Section(L("Language")) { Picker(L("Language"), selection: Binding { words.language } set: { words.choose($0) }) { Text(verbatim: "Ελληνικά").tag(Language.el); Text(verbatim: "English").tag(Language.en) }.pickerStyle(.segmented) }
                Section { Toggle(L("Keep a small picture of the cup with each reading"), isOn: $shelf.keepPictures).tint(Color.cupTeal)
                    Button(L("Delete all past readings"), role: .destructive) { deleting = true }.disabled(shelf.entries.isEmpty)
                } header: { Text(L("On this phone")) } footer: { Text(L("The picture stays on this phone. When this is off, no photo is kept.")) }
                Section { NavigationLink(L("Privacy Policy")) { LegalView(legal: Content.all.privacy) }.accessibilityIdentifier("privacy"); NavigationLink(L("Terms of Use")) { LegalView(legal: Content.all.terms) }.accessibilityIdentifier("termsofuse")
                } footer: { Text(L("Readings have no scientific basis and are for entertainment only. Don’t use them to make medical, legal, financial or safety decisions.")) }
            }.navigationTitle(L("More"))
                .confirmationDialog(L("Delete all past readings? It cannot be undone. Your purchases stay."), isPresented: $deleting, titleVisibility: .visible) { Button(L("Delete all past readings"), role: .destructive) { shelf.clear() } }
        }
    }
}

struct PricesView: View {
    @EnvironmentObject private var wallet: Wallet
    @State private var buying: Item?
    @State private var answer: String?
    @State private var asking = false
    var body: some View {
        Page {
            Note(wallet.balance).accessibilityIdentifier("balance2")
            Offer(title: L("First reading"), price: L("Free"), text: L("One full reading on each phone.")) { EmptyView() }
            Offer(title: L("Single reading"), price: price(.single), text: L("Paid once for each cup you want read.")) { Button(L("Buy one reading")) { buying = .single }.buttonStyle(Wide(filled: false)).disabled(wallet.ledger.lifetime).accessibilityIdentifier("buysingle") }
            Offer(title: L("Lifetime readings"), price: price(.lifetime), text: L("Paid once. Includes every reading for as long as we run the app.")) { Button(wallet.ledger.lifetime ? L("Lifetime active") : L("Get lifetime readings")) { buying = .lifetime }.buttonStyle(Wide()).disabled(wallet.ledger.lifetime).accessibilityIdentifier("buylifetime") }
            if wallet.shopClosed { Problem(L("The App Store is not answering, so prices can’t be shown. Try again later.")) }
            (Text(L("No refund for a change of mind.")).bold() + Text(verbatim: " ") + Text(L("Access starts as soon as you buy, and you expressly agree to give up the 14-day right to cancel. Photos that can’t be read never use up a reading."))).font(.callout)
            Button(L("Restore purchases")) { asking = true; Task { answer = await wallet.restore() ? L("Done. {balance}", ["balance": wallet.balance]) : L("The App Store could not be asked. Try again later."); asking = false } }.disabled(asking).frame(maxWidth: .infinity, minHeight: 44).accessibilityIdentifier("restore")
            Text(L("Restoring brings back lifetime readings. Single readings stay with this phone.")).font(.footnote).foregroundStyle(.secondary)
            if let answer { Note(answer) }
            if !wallet.receipts.isEmpty {
                Title(L("Your purchases"), .title2)
                ForEach(wallet.receipts) { r in
                    HStack { VStack(alignment: .leading) { Text(PurchaseView.name(r.item)); Text(verbatim: "\(r.date.formatted(Date.FormatStyle(date: .abbreviated, time: .omitted).locale(Locale(identifier: Words.shared.language.rawValue)))), \(r.price)").font(.footnote).foregroundStyle(.secondary); if r.waiting { Text(L("Was waiting for approval")).font(.footnote).foregroundStyle(.secondary) } }; Spacer(); ShareLink(item: PurchaseView.proof(r)) { Text(L("Confirmation")) } }
                }
            }
        }.navigationTitle(L("Prices and purchases")).navigationBarTitleDisplayMode(.inline).sheet(item: $buying) { PurchaseView(item: $0) }.task { await wallet.open() }
    }
    private func price(_ item: Item) -> String { wallet.products[item]?.displayPrice ?? "…" }
}

private struct Offer<Action: View>: View {
    let title, price, text: String; @ViewBuilder let action: Action
    var body: some View { VStack(alignment: .leading, spacing: 8) { Text(title).font(.headline); Text(price).font(.system(.title, design: .serif, weight: .semibold)); Text(text).font(.callout); action }.frame(maxWidth: .infinity, alignment: .leading).padding(18).background(Color.cupTile, in: .rect(cornerRadius: 18)) }
}

private struct AboutView: View {
    var body: some View {
        Page {
            Title(L("A custom that travelled with the coffee"))
            Text(L("Coffee reading needs unfiltered coffee, because the fine sediment is what draws the pictures. So it took hold wherever coffee was boiled with its grounds. Nobody can say for certain who read the first cup."))
            ForEach(Content.all.history, id: \.self) { h in VStack(alignment: .leading, spacing: 6) { Title(L(h[0]), .title3); Text(L(h[1])) } }
            Title(L("What a reader looks for"))
            Text(L("Shapes appear in the dark grounds and in the clear gaps between them. Where a shape sits matters too. This is one common convention; families and regions differ."))
            ForEach(Content.all.places + Content.all.shapes, id: \.self) { Text(L($0[0])).bold() + Text(verbatim: " ") + Text(L($0[1])) }
        }.navigationBarTitleDisplayMode(.inline)
    }
}

private struct SupportView: View {
    var body: some View {
        Page {
            Title(L("Common questions"))
            ForEach(Content.all.faq, id: \.self) { q in DisclosureGroup { Text(L(q[1])).frame(maxWidth: .infinity, alignment: .leading).padding(.top, 6) } label: { Text(L(q[0])).font(.headline).multilineTextAlignment(.leading) } }
            Title(L("User support"))
            Text(L("Email us about a purchase, a photo that won’t open, or a reading that went wrong."))
            let email = Content.all.owner.email
            if let url = URL(string: "mailto:\(email)"), !email.isEmpty { Link(email, destination: url).font(.headline) } else { Note(L("The support address is not filled in yet.")) }
        }.navigationBarTitleDisplayMode(.inline)
    }
}

/// The Terms of Use and the Privacy Policy, from content.json.
struct LegalView: View {
    let legal: Content.Legal
    var body: some View {
        Page {
            Title(L(legal.title), .largeTitle)
            Text(L("Last updated: {date}", ["date": Content.all.terms_date])).font(.footnote).foregroundStyle(.secondary)
            if !Content.all.owner.complete { Note(L("Draft. The owner’s details are not filled in yet, so this page is not complete.")) }
            ForEach(Array(legal.blocks.enumerated()), id: \.offset) { _, b in
                switch b[0] {
                case "h": Title(L(b[1]), .title3).padding(.top, 8)
                case "b": Text(L(b[1])).bold()
                case "li": HStack(alignment: .firstTextBaseline, spacing: 10) { Text(verbatim: "•").accessibilityHidden(true); Text(L(b[1])) }
                case "a": if let url = URL(string: b[2]) { Link(L(b[1]), destination: url) }
                case "owner":
                    let o = Content.all.owner
                    ForEach([[L("Name"), o.name], [L("Address"), o.address], [L("Country"), o.country], [L("Email"), o.email]], id: \.self) { r in Text(verbatim: r[0] + ": ").foregroundStyle(.secondary) + Text(verbatim: r[1].isEmpty ? L("[not filled in yet]") : r[1]).bold() }
                default: Text(L(b[1]))
                }
            }
        }.navigationBarTitleDisplayMode(.inline)
    }
}
