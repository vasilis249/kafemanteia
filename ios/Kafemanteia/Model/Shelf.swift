import Foundation

/// Past readings, kept on the phone only.
@MainActor
final class Shelf: ObservableObject {
    struct Entry: Codable, Identifiable {
        struct Saw: Codable, Hashable { let name, place: String }
        let id: UUID, date: Date
        var text: [String], saw: [Saw], picture: Data?
        var whole: String { (text + [L("For entertainment only. No scientific basis.")]).joined(separator: "\n\n") }
    }
    nonisolated static let file = URL.applicationSupportDirectory.appending(path: "readings.json")
    private static let most = 30, pictureKey = "keepPictures"
    @Published private(set) var entries: [Entry]
    /// Photos are not written to the phone unless the person asks for it.
    @Published var keepPictures: Bool {
        didSet {
            UserDefaults.standard.set(keepPictures, forKey: Self.pictureKey)
            if !keepPictures { for i in entries.indices { entries[i].picture = nil }; save() }
        }
    }

    init() {
        entries = (try? JSONDecoder().decode([Entry].self, from: Data(contentsOf: Self.file))) ?? []
        keepPictures = UserDefaults.standard.bool(forKey: Self.pictureKey)
    }

    func put(_ entry: Entry) {
        var e = entry; if !keepPictures { e.picture = nil }
        if let i = entries.firstIndex(where: { $0.id == e.id }) { entries[i].text = e.text; entries[i].saw = e.saw } else { entries.insert(e, at: 0) }
        entries = Array(entries.prefix(Self.most)); save()
    }
    func remove(_ entry: Entry) { entries.removeAll { $0.id == entry.id }; save() }
    func clear() { entries = []; try? FileManager.default.removeItem(at: Self.file) }

    private func save() {
        try? FileManager.default.createDirectory(at: .applicationSupportDirectory, withIntermediateDirectories: true)
        guard let data = try? JSONEncoder().encode(entries), (try? data.write(to: Self.file, options: [.atomic, .completeFileProtection])) != nil else { return }
        var file = Self.file, local = URLResourceValues(); local.isExcludedFromBackup = true // "stays on your phone" includes iCloud backups
        try? file.setResourceValues(local)
    }
}
