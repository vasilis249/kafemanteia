import SwiftUI

extension Color {
    static let cupRed = Color(red: 0.788, green: 0.165, blue: 0.118), cupTeal = Color(red: 0.027, green: 0.361, blue: 0.396)
    static let cupBlue = Color(red: 0.082, green: 0.263, blue: 0.561), cupTile = Color(red: 0.89, green: 0.945, blue: 0.945), cupInk = Color(red: 0.122, green: 0.071, blue: 0.047)
}

struct Title: View {
    let text: String; var style = Font.TextStyle.title
    init(_ text: String, _ style: Font.TextStyle = .title) { self.text = text; self.style = style }
    var body: some View { Text(text).font(.system(style, design: .serif, weight: .semibold)).foregroundStyle(Color.cupInk).accessibilityAddTraits(.isHeader).fixedSize(horizontal: false, vertical: true) }
}

struct Note: View {
    let text: String
    init(_ text: String) { self.text = text }
    var body: some View { Text(text).font(.subheadline).frame(maxWidth: .infinity, alignment: .leading).padding(14).background(Color.cupTile, in: .rect(cornerRadius: 12)) }
}

struct Wide: ButtonStyle {
    var filled = true, tall = false // tall: as high as the button next to it
    @Environment(\.isEnabled) private var enabled
    func makeBody(configuration: Configuration) -> some View {
        configuration.label.font(.body.weight(.semibold)).multilineTextAlignment(.center).padding(.vertical, 14).padding(.horizontal, 14).frame(maxWidth: .infinity, minHeight: 50, maxHeight: tall ? .infinity : nil)
            .foregroundStyle(filled ? Color.white : Color.cupBlue)
            .background { if filled { Capsule().fill(Color.cupRed) } else { Capsule().strokeBorder(Color.cupBlue, lineWidth: 2) } }
            .opacity(!enabled ? 0.45 : configuration.isPressed ? 0.75 : 1).contentShape(.capsule)
    }
}

/// A box to tick, large enough for a thumb.
struct Tick<Words: View>: View {
    @Binding var on: Bool
    let id: String
    @ViewBuilder let words: Words
    var body: some View {
        HStack(alignment: .top, spacing: 6) {
            Button { on.toggle() } label: { Image(systemName: on ? "checkmark.square.fill" : "square").font(.title2).foregroundStyle(on ? Color.cupRed : Color.cupInk).frame(width: 34, height: 44, alignment: .topLeading).contentShape(.rect) }
                .accessibilityIdentifier(id).accessibilityAddTraits(on ? .isSelected : [])
            words.font(.callout).onTapGesture { on.toggle() }
        }
    }
}

/// A scrolling page with even margins.
struct Page<Content: View>: View {
    @ViewBuilder let content: Content
    var body: some View {
        ScrollView { VStack(alignment: .leading, spacing: 18) { content }.padding(20).frame(maxWidth: 640, alignment: .leading).frame(maxWidth: .infinity) }.background(Color.white)
    }
}
