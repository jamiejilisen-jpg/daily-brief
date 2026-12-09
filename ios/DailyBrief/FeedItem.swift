import Foundation

/// A story in the feed, with the edition and topic it belongs to.
struct StoryContext: Hashable {
    let story: Story
    let topicID: String
    let topicTitle: String
    let index: Int
    let count: Int
    let editionKey: String
    let editionDate: String
    let editionLabel: String?
    /// "en" or "nl": which voice reads it when there is no recording.
    let language: String
    /// False for stories from earlier editions, which show an edition badge.
    let isLatest: Bool

    /// "Midday edition · 3 Dec", shown on stories from earlier editions.
    var editionBadge: String? {
        guard !isLatest else { return nil }
        let parser = DateFormatter()
        parser.locale = Locale(identifier: "en_US_POSIX")
        parser.dateFormat = "yyyy-MM-dd"
        parser.timeZone = TimeZone(identifier: "UTC")
        let day = parser.date(from: editionDate).map { date -> String in
            let out = DateFormatter()
            out.locale = Locale(identifier: language == "nl" ? "nl_NL" : "en_GB")
            out.timeZone = TimeZone(identifier: "UTC")
            out.dateFormat = "d MMM"
            return out.string(from: date)
        } ?? editionDate
        return [editionLabel, day].compactMap { $0 }.joined(separator: " · ")
    }
}

extension StoryContext: Identifiable {
    var id: String { "\(editionKey)/\(story.id)" }
}

/// One full-screen page in the swipe feed.
enum FeedItem: Identifiable, Hashable {
    case story(StoryContext)
    /// Placeholder at the bottom that loads the next earlier edition when reached.
    case loadMore
    /// Shown when there are no earlier editions left.
    case end
    /// Shown instead of earlier editions for readers without Premium.
    case premiumTeaser

    static let loadMoreID = "load-more"

    var id: String {
        switch self {
        case .story(let context): "\(context.editionKey)/\(context.story.id)"
        case .loadMore: Self.loadMoreID
        case .end: "end"
        case .premiumTeaser: "premium"
        }
    }

    var context: StoryContext? {
        if case .story(let context) = self { return context }
        return nil
    }

    /// Pre-recorded voice-over, if the edition has one; otherwise the iPhone voice reads `spokenText`.
    var audio: AudioClip? { context?.story.audio }
    var topicID: String? { context?.topicID }
    var spokenText: String { context?.story.spokenText ?? "" }

    /// The newest edition's stories, then each earlier edition's, without intro pages.
    /// `latestCount`: how many of `editions` are the newest (one per region followed).
    /// `locked`: more editions exist but need Premium, so the feed ends with the Premium page.
    static func feed(for editions: [Edition], latestCount: Int = 1, canLoadMore: Bool,
                     hiddenTopics: Set<String> = [], locked: Bool = false) -> [FeedItem] {
        var items: [FeedItem] = []
        for (position, edition) in editions.enumerated() {
            for topic in edition.topics where !hiddenTopics.contains(topic.id) {
                for (index, story) in topic.stories.enumerated() {
                    items.append(.story(StoryContext(
                        story: story, topicID: topic.id, topicTitle: topic.title,
                        index: index + 1, count: topic.stories.count,
                        editionKey: edition.key, editionDate: edition.date,
                        editionLabel: edition.editionLabel, language: edition.languageCode,
                        isLatest: position < latestCount
                    )))
                }
            }
        }
        items.append(locked ? .premiumTeaser : canLoadMore ? .loadMore : .end)
        return items
    }
}

/// The sentence currently being read, split around the word being spoken.
struct CaptionLine: Equatable {
    var before: String
    var word: String
    var after: String

    static func current(in text: String, spokenRange: NSRange?) -> CaptionLine {
        let sentences = sentenceRanges(in: text)
        guard let first = sentences.first else { return CaptionLine(before: "", word: "", after: text) }
        guard let spoken = spokenRange,
              let wordRange = Range(spoken, in: text),
              let sentence = sentences.first(where: { $0.contains(wordRange.lowerBound) }) ?? sentences.last
        else {
            return CaptionLine(before: "", word: "", after: String(text[first]).trimmed)
        }
        let start = wordRange.lowerBound < sentence.lowerBound ? sentence.lowerBound : wordRange.lowerBound
        let end = min(wordRange.upperBound, sentence.upperBound)
        guard start <= end else { return CaptionLine(before: "", word: "", after: String(text[sentence]).trimmed) }
        return CaptionLine(
            before: String(text[sentence.lowerBound..<start]).trimmedLeading,
            word: String(text[start..<end]),
            after: String(text[end..<sentence.upperBound]).trimmedTrailing
        )
    }

    /// Splits after . ! ? (plus any closing quote) when the next word starts with a
    /// capital letter, digit or opening quote. Narration scripts avoid abbreviations,
    /// so this simple rule is enough and behaves the same on every platform.
    static func sentenceRanges(in text: String) -> [Range<String.Index>] {
        let closers: Set<Character> = ["\"", "'", "\u{201D}", "\u{2019}", ")"]
        let openers: Set<Character> = ["\"", "\u{201C}"]
        var ranges: [Range<String.Index>] = []
        var start = text.startIndex
        var index = text.startIndex
        while index < text.endIndex {
            var next = text.index(after: index)
            if ".!?".contains(text[index]) {
                while next < text.endIndex, closers.contains(text[next]) {
                    next = text.index(after: next)
                }
                var lookahead = next
                while lookahead < text.endIndex, text[lookahead].isWhitespace {
                    lookahead = text.index(after: lookahead)
                }
                if lookahead > next, lookahead < text.endIndex {
                    let first = text[lookahead]
                    if first.isUppercase || first.isNumber || openers.contains(first) {
                        ranges.append(start..<next)
                        start = lookahead
                        next = lookahead
                    }
                }
            }
            index = next
        }
        if start < text.endIndex { ranges.append(start..<text.endIndex) }
        return ranges
    }
}

private extension String {
    var trimmed: String { trimmingCharacters(in: .whitespacesAndNewlines) }
    var trimmedLeading: String { String(drop(while: \.isWhitespace)) }
    var trimmedTrailing: String {
        var copy = self
        while copy.last?.isWhitespace == true { copy.removeLast() }
        return copy
    }
}
