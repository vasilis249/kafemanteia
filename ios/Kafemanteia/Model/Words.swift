import SwiftUI

enum Language: String, CaseIterable { case el, en }

/// The language of the app. The English text in the code is the key; Resources/el.json holds the Greek.
final class Words: ObservableObject {
    static let shared = Words()
    private static let key = "language"
    private let greek: [String: String]
    @Published private(set) var language: Language
    @Published private(set) var chosen: Bool

    private init() {
        greek = (try? JSONDecoder().decode([String: String].self, from: Bundle.main.contents("el", "json"))) ?? [:]
        let saved = UserDefaults.standard.string(forKey: Self.key).flatMap(Language.init)
        language = saved ?? (Locale.preferredLanguages.first?.hasPrefix("el") == true ? .el : .en)
        chosen = saved != nil
    }

    func choose(_ new: Language) {
        UserDefaults.standard.set(new.rawValue, forKey: Self.key)
        language = new; chosen = true
    }

    func text(_ key: String) -> String { language == .el ? greek[key] ?? key : key }
}

/// A text in the chosen language. {name} in the text is replaced by what is given.
func L(_ key: String, _ given: [String: String] = [:]) -> String {
    given.reduce(Words.shared.text(key)) { $0.replacingOccurrences(of: "{\($1.key)}", with: $1.value) }
}

extension Bundle {
    func contents(_ name: String, _ type: String) throws -> Data {
        guard let url = url(forResource: name, withExtension: type) else { throw CocoaError(.fileNoSuchFile) }
        return try Data(contentsOf: url)
    }
}

/// The longer texts: history, questions, terms, privacy policy, and who the owner is.
struct Content: Decodable {
    struct Owner: Decodable {
        let name, address, country, email: String
        var complete: Bool { ![name, address, country, email].contains("") }
    }
    struct Legal: Decodable { let title: String; let blocks: [[String]] }
    let owner: Owner, terms_date: String, history, faq, prepare, photo, places, shapes: [[String]], privacy, terms: Legal
    static let all: Content = try! JSONDecoder().decode(Content.self, from: Bundle.main.contents("content", "json")) // part of the app; a test opens it
}
