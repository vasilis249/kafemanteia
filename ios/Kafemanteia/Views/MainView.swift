import SwiftUI

/// The first screen ever shown: the app speaks Greek and English.
struct LanguageView: View {
    @EnvironmentObject private var words: Words
    var body: some View {
        VStack(spacing: 28) {
            Image("Cup").resizable().scaledToFit().frame(maxWidth: 260).clipShape(.circle).accessibilityHidden(true)
            VStack(spacing: 4) { Text(verbatim: "Διάλεξε γλώσσα"); Text(verbatim: "Choose a language") }.font(.system(.title2, design: .serif, weight: .semibold)).foregroundStyle(.white)
            VStack(spacing: 12) {
                Button { words.choose(.el) } label: { Text(verbatim: "Ελληνικά") }.accessibilityIdentifier("el")
                Button { words.choose(.en) } label: { Text(verbatim: "English") }.accessibilityIdentifier("en")
            }.buttonStyle(Wide())
        }.padding(28).frame(maxWidth: 480).frame(maxWidth: .infinity, maxHeight: .infinity).background(Color.cupTeal)
    }
}

struct MainView: View {
    enum Tab { case read, past, guide, more }
    @State private var tab = Tab.read
    var body: some View {
        TabView(selection: $tab) {
            ReadView(guide: { tab = .guide }).tabItem { Label(L("Reading"), systemImage: "cup.and.saucer") }.tag(Tab.read)
            PastView().tabItem { Label(L("Past"), systemImage: "book") }.tag(Tab.past)
            GuideView(read: { tab = .read }).tabItem { Label(L("Photo"), systemImage: "camera") }.tag(Tab.guide)
            MoreView().tabItem { Label(L("More"), systemImage: "ellipsis.circle") }.tag(Tab.more)
        }
    }
}
