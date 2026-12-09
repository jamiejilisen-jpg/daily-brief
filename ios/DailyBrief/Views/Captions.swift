import SwiftUI

/// How the caption (the sentence being read) looks. Each reader can pick one in the ⋯ menu;
/// the choice is stored on their phone.
enum CaptionStyle: String, CaseIterable, Identifiable {
    case outline, bursts, subtitle, pill, readAlong

    static let storageKey = "captionStyle"
    static let standard: CaptionStyle = .outline

    var id: String { rawValue }

    var title: String {
        let title: String
        switch self {
        case .outline: title = "Bold outline"
        case .bursts: title = "Short bursts"
        case .subtitle: title = "Subtitle strip"
        case .pill: title = "Word highlight"
        case .readAlong: title = "Read-along"
        }
        return NSLocalizedString(title, comment: "caption style")
    }
}

/// The caption in the chosen style, placed where that style belongs on the screen.
struct CaptionView: View {
    let caption: CaptionLine
    let style: CaptionStyle

    private static let highlight = Color.yellow
    private static let pill = Color(red: 0.25, green: 0.76, blue: 0.71)

    var body: some View {
        Group {
            switch style {
            case .outline:
                Text(sentence(word: Self.highlight))
                    .font(.title3.weight(.heavy))
                    .multilineTextAlignment(.center)
                    .lineLimit(5)
                    .minimumScaleFactor(0.8)
                    .textOutline()
                    .centered()

            case .bursts:
                Text(burst())
                    .font(.system(size: 32, weight: .black, design: .rounded))
                    .multilineTextAlignment(.center)
                    .lineLimit(2)
                    .minimumScaleFactor(0.6)
                    .textOutline(width: 2)
                    .centered()

            case .subtitle:
                Text(caption.before + caption.word + caption.after)
                    .font(.callout.weight(.medium))
                    .foregroundStyle(.white)
                    .multilineTextAlignment(.center)
                    .lineLimit(3)
                    .padding(.horizontal, 14)
                    .padding(.vertical, 10)
                    .frame(maxWidth: .infinity)
                    .background(.black.opacity(0.75))
                    // Lower third, just above the headline.
                    .frame(maxHeight: .infinity, alignment: .bottom)
                    .padding(.bottom, 250)

            case .pill:
                Text(sentence(word: .white, wordBackground: Self.pill))
                    .font(.title3.weight(.heavy))
                    .multilineTextAlignment(.center)
                    .lineLimit(5)
                    .minimumScaleFactor(0.8)
                    .textOutline()
                    .centered()

            case .readAlong:
                Text(sentence(before: .white, word: Self.highlight, after: .white.opacity(0.45)))
                    .font(.title3.weight(.bold))
                    .multilineTextAlignment(.center)
                    .lineLimit(6)
                    .minimumScaleFactor(0.8)
                    .textOutline(width: 1)
                    .centered()
            }
        }
        .animation(nil, value: caption)
        .accessibilityHidden(true) // VoiceOver users hear the narration itself
    }

    /// The whole sentence with the spoken word coloured (and optionally backed).
    private func sentence(before: Color = .white, word: Color, wordBackground: Color? = nil,
                          after: Color = .white) -> AttributedString {
        var start = AttributedString(caption.before)
        start.foregroundColor = before
        var current = AttributedString(caption.word)
        current.foregroundColor = word
        if let wordBackground { current.backgroundColor = wordBackground }
        var rest = AttributedString(caption.after)
        rest.foregroundColor = after
        return start + current + rest
    }

    /// Only the words around the spoken one: previous, current, next.
    private func burst() -> AttributedString {
        let before = caption.before.split(separator: " ")
        let after = caption.after.split(separator: " ")
        guard !caption.word.isEmpty else {
            var opening = AttributedString(after.prefix(3).joined(separator: " "))
            opening.foregroundColor = .white
            return opening
        }
        var previous = AttributedString(before.last.map { "\($0) " } ?? "")
        previous.foregroundColor = .white
        var current = AttributedString(caption.word)
        current.foregroundColor = Self.highlight
        var next = AttributedString(after.first.map { " \($0)" } ?? "")
        next.foregroundColor = .white
        return previous + current + next
    }
}

private extension View {
    /// A black outline around text, so it stays readable on any photo.
    func textOutline(width: CGFloat = 1.5) -> some View {
        shadow(color: .black, radius: 0, x: width, y: width)
            .shadow(color: .black, radius: 0, x: -width, y: -width)
            .shadow(color: .black, radius: 0, x: width, y: -width)
            .shadow(color: .black, radius: 0, x: -width, y: width)
            .shadow(color: .black.opacity(0.5), radius: 6)
    }

    func centered() -> some View {
        padding(.horizontal, 24)
            .frame(maxWidth: .infinity, maxHeight: .infinity)
    }
}
