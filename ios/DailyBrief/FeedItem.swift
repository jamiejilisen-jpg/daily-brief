import Foundation

/// One full-screen page in the swipe feed.
enum FeedItem: Identifiable, Hashable {
    case intro(Topic)
    case story(Story, topicID: String, index: Int, count: Int)
    case end(text: String, audio: AudioClip?)

    static let defaultOutro = "That's your Daily Brief for today. Check the sources on each story for the full reporting."

    var id: String {
        switch self {
        case .intro(let topic): "intro-\(topic.id)"
        case .story(let story, _, _, _): story.id
        case .end: "end"
        }
    }

    /// Pre-recorded voice-over, if the edition has one; otherwise the iPhone voice reads `spokenText`.
    var audio: AudioClip? {
        switch self {
        case .intro(let topic): topic.introAudio
        case .story(let story, _, _, _): story.audio
        case .end(_, let audio): audio
        }
    }

    var topicID: String? {
        switch self {
        case .intro(let topic): topic.id
        case .story(_, let topicID, _, _): topicID
        case .end: nil
        }
    }

    var spokenText: String {
        switch self {
        case .intro(let topic): topic.introNarration ?? "\(topic.title). \(topic.overview)"
        case .story(let story, _, _, _): story.spokenText
        case .end(let text, _): text
        }
    }

    /// Topic intro, then its stories, for every topic; then a closing page.
    static func feed(for edition: Edition) -> [FeedItem] {
        var items: [FeedItem] = []
        for topic in edition.topics where !topic.stories.isEmpty {
            items.append(.intro(topic))
            for (index, story) in topic.stories.enumerated() {
                items.append(.story(story, topicID: topic.id, index: index + 1, count: topic.stories.count))
            }
        }
        items.append(.end(text: edition.outroNarration ?? defaultOutro, audio: edition.outroAudio))
        return items
    }
}

extension Topic {
    /// Rough listening time: spoken English is about 160 words per minute at normal speed.
    var listeningMinutes: Int {
        let text = ([introNarration ?? overview] + stories.map(\.spokenText)).joined(separator: " ")
        let words = text.split(whereSeparator: \.isWhitespace).count
        return max(1, Int((Double(words) / 160).rounded(.up)))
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
