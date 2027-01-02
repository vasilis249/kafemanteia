import PhotosUI
import SwiftUI

struct ReadView: View {
    @EnvironmentObject private var reader: Reader
    let guide: () -> Void
    var body: some View {
        Group {
            switch reader.step {
            case .start: StartView(guide: guide)
            case .aim: AimView()
            case .wait: WaitView()
            case .result: ResultView()
            }
        }.transition(.opacity)
    }
}

private struct StartView: View {
    @EnvironmentObject private var reader: Reader
    @EnvironmentObject private var wallet: Wallet
    let guide: () -> Void
    @State private var camera = false
    @State private var refused = false
    @State private var picked: PhotosPickerItem?
    var body: some View {
        Page {
            Image("Cup").resizable().scaledToFit().clipShape(.rect(cornerRadius: 18)).accessibilityLabel(L("A coffee cup from above, with dried grounds showing a bird and a ring"))
            Title(L("Coffee Fortune Reading"), .largeTitle)
            Text(L("Finish your coffee, turn the cup over, and photograph what the grounds leave behind. You get a written reading of the shapes in your own cup."))
            Note(wallet.balance).accessibilityIdentifier("balance")
            if let problem = reader.problem { Problem(problem) }
            if refused {
                Problem(L("The camera is not allowed for this app. You can allow it in Settings, or choose a photo."))
                Button(L("Open Settings")) { if let u = URL(string: UIApplication.openSettingsURLString) { UIApplication.shared.open(u) } }
            }
            VStack(spacing: 12) {
                if CameraView.exists { Button(L("Take a photo")) { Task { if await CameraView.allowed() { refused = false; camera = true } else { refused = true } } }.buttonStyle(Wide()) }
                PhotosPicker(selection: $picked, matching: .images) { Text(L("Choose a photo")) }.buttonStyle(Wide(filled: !CameraView.exists))
                Button(L("Use the example cup")) { reader.open(UIImage(named: "Cup"), handle: 90) }.buttonStyle(Wide(filled: false)).accessibilityIdentifier("example")
            }
            Button(L("How to take the photo"), action: guide).frame(maxWidth: .infinity)
            Text(L("Your photo stays on your phone. It is not sent anywhere. Readings are for entertainment only.")).font(.footnote).foregroundStyle(.secondary)
        }
        .fullScreenCover(isPresented: $camera) { CameraView { image in camera = false; if let image { reader.open(image) } }.ignoresSafeArea() }
        .onChange(of: picked) { _, item in
            guard let item else { return }
            picked = nil
            Task { let data = try? await item.loadTransferable(type: Data.self); reader.open(data.flatMap(UIImage.init(data:))) }
        }
    }
}

struct Problem: View {
    let text: String
    init(_ text: String) { self.text = text }
    var body: some View { Label(text, systemImage: "exclamationmark.circle").font(.callout.weight(.medium)).foregroundStyle(Color.cupRed).accessibilityIdentifier("problem") }
}

private struct AimView: View {
    @EnvironmentObject private var reader: Reader
    @EnvironmentObject private var wallet: Wallet
    @AppStorage("terms") private var accepted = ""
    @State private var ticked = false
    @State private var terms = false
    @State private var buying: Item?
    @State private var dragged = CGSize.zero
    @State private var pinched = 1.0
    private var agreed: Bool { accepted == Content.all.terms_date }
    var body: some View { ScrollViewReader { page in screen(page) } }
    private func screen(_ page: ScrollViewProxy) -> some View {
        Page {
            Title(L("Does the circle fit the rim?"))
            Text(L("If not, drag it with your finger and change its size. Put the red dot where the handle is."))
            if let photo = reader.photo {
                GeometryReader { g in
                    let k = g.size.width / photo.size.width
                    ZStack {
                        Image(uiImage: photo).resizable()
                        Ring(circle: reader.circle, handle: reader.handle, k: k)
                        // Only a finger inside the circle moves it, and then the page stands still. Beside it the page scrolls.
                        Color.clear.contentShape(.circle).frame(width: reader.circle.r * 2 * k, height: reader.circle.r * 2 * k).position(x: reader.circle.x * k, y: reader.circle.y * k)
                            .highPriorityGesture(DragGesture(minimumDistance: 2, coordinateSpace: .named("photo")).onChanged { d in
                                move((d.translation.width - dragged.width) / k, (d.translation.height - dragged.height) / k, photo.size); dragged = d.translation
                            }.onEnded { _ in dragged = .zero })
                            .simultaneousGesture(MagnifyGesture().onChanged { m in size(reader.circle.r * m.magnification / pinched, photo.size); pinched = m.magnification }.onEnded { _ in pinched = 1 })
                    }.coordinateSpace(.named("photo"))
                }.aspectRatio(photo.size, contentMode: .fit).clipShape(.rect(cornerRadius: 16)).accessibilityLabel(L("The photo with the circle. Use the sliders below to change it."))
                let short = min(photo.size.width, photo.size.height)
                Slide(name: L("Size of the circle"), value: Binding { reader.circle.r / short } set: { reader.circle.r = $0 * short }, range: 0.1...0.75)
                Slide(name: L("Position of the handle"), value: $reader.handle, range: 0...360)
            }
            if !agreed {
                Tick(on: $ticked, id: "terms") { Text(L("I accept the Terms of Use, and I understand that readings are for entertainment only and have no scientific basis.")) }.id("terms")
                Button(L("Read the Terms of Use")) { terms = true }
            }
        }
        .safeAreaInset(edge: .bottom) { // always in view, so that nobody has to scroll past the photo
            VStack(alignment: .leading, spacing: 10) {
                if let problem = reader.problem { Problem(problem) }
                HStack(spacing: 10) {
                    Button(L("Another photo")) { reader.again() }.buttonStyle(Wide(filled: false, tall: true))
                    Button(wallet.canRead ? L("Read my cup") : L("Get a reading")) { start(page) }.buttonStyle(Wide(tall: true)).accessibilityIdentifier("read")
                }.fixedSize(horizontal: false, vertical: true)
            }.padding(.horizontal, 20).padding(.vertical, 10).frame(maxWidth: 640).frame(maxWidth: .infinity).background(Color.white)
        }
        .sheet(isPresented: $terms) { NavigationStack { LegalView(legal: Content.all.terms).toolbar { Button(L("Close")) { terms = false } } } }
        .sheet(item: $buying) { PurchaseView(item: $0) }
    }
    private func start(_ page: ScrollViewProxy) {
        if !agreed {
            guard ticked else { reader.problem = L("Tick the box to accept the Terms of Use first."); withAnimation { page.scrollTo("terms", anchor: .center) }; return }
            accepted = Content.all.terms_date
        }
        guard wallet.writable else { reader.problem = L("This phone does not let the app remember anything, so it cannot give a reading. Restart the phone and try again."); return }
        if wallet.canRead { Task { await reader.read() } } else { buying = .single }
    }
    private func move(_ dx: Double, _ dy: Double, _ size: CGSize) {
        reader.circle.x = min(size.width, max(0, reader.circle.x + dx)); reader.circle.y = min(size.height, max(0, reader.circle.y + dy))
    }
    private func size(_ r: Double, _ size: CGSize) { let short = min(size.width, size.height); reader.circle.r = min(short * 0.75, max(short * 0.1, r)) }
}

private struct Ring: View {
    let circle: Circle, handle: Double, k: Double
    var body: some View {
        Canvas { c, _ in
            let r = circle.r * k, x = circle.x * k, y = circle.y * k, a = handle * .pi / 180
            let ring = Path(ellipseIn: CGRect(x: x - r, y: y - r, width: 2 * r, height: 2 * r)), dot = Path(ellipseIn: CGRect(x: x + sin(a) * r - 10, y: y - cos(a) * r - 10, width: 20, height: 20))
            c.stroke(ring, with: .color(.white), lineWidth: 5); c.stroke(ring, with: .color(.cupBlue), lineWidth: 2.5)
            c.fill(dot, with: .color(.cupRed)); c.stroke(dot, with: .color(.white), lineWidth: 2)
        }.allowsHitTesting(false)
    }
}

private struct Slide: View {
    let name: String; @Binding var value: Double; let range: ClosedRange<Double>
    var body: some View { VStack(alignment: .leading, spacing: 2) { Text(name).font(.callout.weight(.semibold)).accessibilityHidden(true); Slider(value: $value, in: range) { Text(name) } } }
}

private struct WaitView: View {
    @EnvironmentObject private var reader: Reader
    var body: some View {
        VStack(spacing: 22) { Title(L("Looking at the grounds…")); ProgressView(value: reader.progress) }.padding(32).frame(maxWidth: 480).frame(maxWidth: .infinity, maxHeight: .infinity).background(Color.white)
    }
}

private struct ResultView: View {
    @EnvironmentObject private var reader: Reader
    @EnvironmentObject private var words: Words
    var body: some View {
        Page {
            if let cup = reader.cup { CupMap(cup: cup) }
            Text(reader.looking ? L("Looking there…") : L("Do you see something I missed? Tap it in the photo.")).font(.footnote).foregroundStyle(.secondary)
            if let telling = reader.telling {
                Title(L("What the cup says"))
                VStack(alignment: .leading, spacing: 14) { ForEach(telling.paragraphs, id: \.self) { Text($0).font(.system(.body, design: .serif)).lineSpacing(5) } }
                    .textSelection(.enabled).accessibilityElement(children: .contain).accessibilityIdentifier("reading")
                Note(telling.note)
                if !reader.charged { Text(L("No reading was used.")).font(.footnote).foregroundStyle(.secondary) }
                ShareLink(item: (telling.paragraphs + [telling.note]).joined(separator: "\n\n")) { Label(L("Share"), systemImage: "square.and.arrow.up") }.buttonStyle(Wide(filled: false))
            } else { Problem(L("Something went wrong and I didn't finish. Try again.")) }
            Button(L("Another cup")) { reader.again() }.buttonStyle(Wide()).accessibilityIdentifier("again")
            Title(L("What I saw"))
            Text(L("The names are likenesses, not certainties, and some will be wrong. Where something stands out without clearly looking like anything, I ask you. If you see something else, change it and the reading changes too.")).font(.subheadline).foregroundStyle(.secondary)
            ForEach(reader.marks) { Divider(); MarkView(mark: $0) }
        }.task(id: words.language) { if reader.spoken != words.language { reader.tell() } }
    }
}

private struct CupMap: View {
    @EnvironmentObject private var reader: Reader
    let cup: UIImage
    var body: some View {
        GeometryReader { g in
            let k = g.size.width / Double(See.size)
            ZStack(alignment: .topLeading) {
                Image(uiImage: cup).resizable()
                ForEach(reader.marks) { m in
                    let hue = reader.telling?.outcome[m.key] == "chosen" ? Color.cupRed : .cupBlue, side = m.spot.side * k, x = m.spot.x * k, y = m.spot.y * k
                    SwiftUI.Circle().stroke(.white, lineWidth: 5).overlay(SwiftUI.Circle().stroke(hue, style: StrokeStyle(lineWidth: 2.5, dash: m.symbol == Reader.unclear ? [6, 5] : []))).frame(width: side, height: side).position(x: x, y: y)
                    Text(verbatim: "\(m.id)").font(.caption.bold()).foregroundStyle(.white).frame(width: 22, height: 22).background(hue, in: .circle).overlay(SwiftUI.Circle().stroke(.white, lineWidth: 1.5)).position(x: x + side * 0.35, y: y - side * 0.35)
                }
            }.contentShape(.rect).onTapGesture { p in Task { await reader.look(x: p.x / k, y: p.y / k) } }
        }.aspectRatio(1, contentMode: .fit).clipShape(.rect(cornerRadius: 16)).accessibilityLabel(L("Your cup, with the shapes numbered"))
    }
}

private struct MarkView: View {
    @EnvironmentObject private var reader: Reader
    @EnvironmentObject private var words: Words
    let mark: Reader.Mark
    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            HStack(alignment: .top, spacing: 14) {
                if let piece { Image(uiImage: piece).resizable().frame(width: 64, height: 64).clipShape(.rect(cornerRadius: 10)).accessibilityHidden(true) }
                VStack(alignment: .leading, spacing: 8) {
                    if mark.symbol == Reader.unclear && !mark.asked { // too weak to name: ask
                        Text(L("Something stands out here. Does it remind you of…")).font(.callout.weight(.semibold))
                        ForEach(mark.spot.candidates, id: \.symbol) { c in Button(reader.called(c.symbol)) { reader.name(mark, c.symbol) }.buttonStyle(.bordered).tint(Color.cupBlue) }
                    }
                    Menu {
                        Button(L("I see nothing here")) { reader.name(mark, Reader.unclear) }
                        Section(L("It looks like")) { ForEach(mark.spot.candidates, id: \.symbol) { c in Button(reader.called(c.symbol)) { reader.name(mark, c.symbol) } } }
                        Menu(L("All symbols")) { ForEach(reader.everyName) { n in Button(n.text(words.language)) { reader.name(mark, n.id) } } }
                    } label: { Label(mark.symbol == Reader.unclear ? L("I see nothing here") : reader.called(mark.symbol), systemImage: "chevron.up.chevron.down").font(.body.weight(.semibold)).frame(minHeight: 44) }
                    Text(verbatim: "\(mark.id). \(reader.telling?.places[mark.key] ?? "") · \(reader.strength(mark))").font(.footnote).foregroundStyle(.secondary)
                    if let why = reader.left(mark) { Text(why).font(.footnote).foregroundStyle(.secondary) }
                }
            }
            if let used = reader.telling?.used.first(where: { $0.id == mark.key }) {
                DisclosureGroup(L("What the sources say")) {
                    VStack(alignment: .leading, spacing: 12) {
                        ForEach(used.meanings, id: \.self) { m in
                            VStack(alignment: .leading, spacing: 4) {
                                Text(verbatim: words.language == .el ? "«\(m.text)»" : "“\(m.en)” (\(L("our translation of")) «\(m.text)»)").font(.callout)
                                if let url = URL(string: m.url) { Link(m.title, destination: url).font(.footnote) }
                            }
                        }
                    }.frame(maxWidth: .infinity, alignment: .leading).padding(.top, 8)
                }.font(.callout.weight(.semibold))
            }
        }
    }
    private var piece: UIImage? {
        let s = mark.spot
        return reader.cup?.cgImage?.cropping(to: CGRect(x: s.x - s.side / 2, y: s.y - s.side / 2, width: s.side, height: s.side)).map { UIImage(cgImage: $0) }
    }
}
