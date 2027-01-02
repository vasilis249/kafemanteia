// INTERPRETING. Runs scan/tell.js, the same rules and words as the web page, inside the app.
// It gets the names and places of the figures. It never gets the photo.
import Foundation
import JavaScriptCore

struct Figure: Encodable { let id: String; let symbol: String; let zone: String; let clock: Int?; let size: String; let confidence: Double; let attributes: [String] }

struct Telling: Decodable {
    struct Meaning: Decodable, Hashable { let text, en, title, url: String }
    struct Used: Decodable, Identifiable { let id, name, place: String; let meanings: [Meaning] }
    let paragraphs: [String], used: [Used], outcome: [String: String], places: [String: String], note: String
}

final class Teller {
    struct Name: Decodable, Identifiable { let id, el, en: String; func text(_ l: Language) -> String { l == .el ? el : en } }
    let symbols: [Name], limits: PhotoLimits
    private let js: JSContext

    init(code: String, data: String) throws {
        guard let js = JSContext() else { throw CocoaError(.featureUnsupported) }
        self.js = js
        js.evaluateScript(code)
        js.evaluateScript("""
        let DATA;
        function start(text) { DATA = JSON.parse(text); return JSON.stringify({ limits: DATA.photo, symbols: Object.entries(DATA.symbols).map(([id, s]) => ({ id, el: s.name, en: s.name_en })) }); }
        function tell(text, lang) {
          const shapes = JSON.parse(text), s = Tell.interpret(shapes, DATA), lines = Tell.write(s, DATA, lang);
          return JSON.stringify({
            paragraphs: ["mood", "past_present", "near_future", "advice", "wish"].map(n => lines.filter(l => l.section === n).map(l => l.text).join(" ")).filter(Boolean),
            used: s.symbols.map(r => ({ id: r.id, name: lang === "el" ? r.name : r.name_en, place: Tell.placeText(r.zone, r.clock, lang),
              meanings: r.meanings.map(m => ({ text: m.text, en: m.en, title: DATA.sources[m.source].title, url: DATA.sources[m.source].url })) })),
            outcome: s.outcome, places: Object.fromEntries(shapes.map(x => [x.id, Tell.placeText(x.zone, x.clock, lang)])), note: Tell.note(lang) });
        }
        """)
        struct Start: Decodable { let limits: PhotoLimits; let symbols: [Name] }
        guard let text = js.objectForKeyedSubscript("start").call(withArguments: [data])?.toString(), js.exception == nil else { throw CocoaError(.fileReadCorruptFile) }
        let start = try JSONDecoder().decode(Start.self, from: Data(text.utf8))
        symbols = start.symbols; limits = start.limits
    }

    convenience init(bundle: Bundle = .main) throws {
        try self.init(code: String(decoding: bundle.contents("tell", "js"), as: UTF8.self), data: String(decoding: bundle.contents("data", "json"), as: UTF8.self))
    }

    func tell(_ shapes: [Figure], _ language: Language) throws -> Telling {
        js.exception = nil
        let given = String(decoding: try JSONEncoder().encode(shapes), as: UTF8.self)
        guard let text = js.objectForKeyedSubscript("tell").call(withArguments: [given, language.rawValue])?.toString(), js.exception == nil else { throw CocoaError(.coderInvalidValue) }
        return try JSONDecoder().decode(Telling.self, from: Data(text.utf8))
    }
}
