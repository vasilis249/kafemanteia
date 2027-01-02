import SwiftUI

@main
struct KafemanteiaApp: App {
    @StateObject private var words = Words.shared
    @StateObject private var wallet: Wallet
    @StateObject private var shelf: Shelf
    @StateObject private var reader: Reader
    @Environment(\.scenePhase) private var phase
    @State private var tab = MainView.Tab.read // kept here, so that changing the language does not change the screen

    init() {
        #if DEBUG
        Rehearsal.prepare()
        #endif
        let wallet = Wallet(), shelf = Shelf()
        _wallet = StateObject(wrappedValue: wallet)
        _shelf = StateObject(wrappedValue: shelf)
        _reader = StateObject(wrappedValue: Reader(wallet: wallet, shelf: shelf))
    }

    var body: some Scene {
        WindowGroup {
            Group {
                if words.chosen { MainView(tab: $tab).id(words.language) } else { LanguageView() }
            }
            .environmentObject(words).environmentObject(wallet).environmentObject(shelf).environmentObject(reader)
            .environment(\.locale, Locale(identifier: words.language.rawValue))
            .tint(Color.cupRed)
            .onChange(of: phase) { _, now in if now == .active { Task { await wallet.refresh() } } }
        }
    }
}

#if DEBUG
/// For the automatic tests only. This code is not in the version that goes to the App Store.
enum Rehearsal {
    static func prepare() {
        let given = ProcessInfo.processInfo.arguments
        guard given.contains("-fresh") else { return }
        Keychain.wipe()
        if let id = Bundle.main.bundleIdentifier { UserDefaults.standard.removePersistentDomain(forName: id) }
        try? FileManager.default.removeItem(at: Shelf.file)
    }
}
#endif
