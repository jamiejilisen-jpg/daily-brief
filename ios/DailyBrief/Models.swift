import Foundation

// Mirrors the JSON written by backend/generate.py (snake_case keys are converted automatically).

struct Edition: Codable, Hashable {
    let date: String
    /// Unique per edition, e.g. "2026-12-02-0531" (older editions: none).
    let editionId: String?
    /// "Morning edition", "Midday edition" or "Evening edition".
    let editionLabel: String?
    let generatedAt: String
    let model: String
    let isSample: Bool
    let methodology: String
    let topics: [Topic]
    let outroNarration: String?
    let outroAudio: AudioClip?
}

/// A pre-recorded voice-over clip. `url` is relative to the edition's address.
struct AudioClip: Codable, Hashable {
    let url: String
    let presenter: String?
    /// When each sentence is spoken (absent for voice services recorded in one piece).
    let segments: [AudioSegment]?
    let duration: Double?

    var resolvedURL: URL? { AppConfig.resolve(url) }
}

/// One sentence in a recording: its time span and where it sits in the text (UTF-16 offsets).
struct AudioSegment: Codable, Hashable {
    let start: Double
    let end: Double
    let textStart: Int
    let textEnd: Int
}

extension AudioClip {
    /// The text position being spoken at `time`, using the sentence timings: within a
    /// sentence, progress is spread over its characters; in the pause after a sentence,
    /// the position stays on its last word.
    func textPosition(at time: Double) -> Int? {
        guard let segments, !segments.isEmpty else { return nil }
        guard let index = segments.lastIndex(where: { $0.start <= time }) else {
            return segments[0].textStart
        }
        let segment = segments[index]
        guard time < segment.end, segment.end > segment.start else {
            return max(segment.textStart, segment.textEnd - 2)
        }
        let progress = (time - segment.start) / (segment.end - segment.start)
        return segment.textStart + Int(progress * Double(segment.textEnd - segment.textStart))
    }
}

struct Topic: Codable, Hashable, Identifiable {
    let id: String
    let title: String
    let overview: String
    let introNarration: String?
    let introAudio: AudioClip?
    let image: StoryImage?
    let stories: [Story]

    /// "Markets & Economy" -> "Markets", for the topic picker.
    var shortTitle: String {
        title.components(separatedBy: " ").first ?? title
    }
}

struct Story: Codable, Hashable, Identifiable {
    let id: String
    let headline: String
    let summary: String
    let keyFacts: [String]
    let perspectives: [Perspective]
    let framingNote: String
    let unknowns: [String]
    let whyItMatters: String
    let narration: String?
    let keyFigure: String?
    let keyFigureLabel: String?
    let location: String?
    let image: StoryImage?
    /// Up to three photos from different outlets (older editions only have `image`).
    let images: [StoryImage]?
    let audio: AudioClip?
    let coverage: Coverage
    let blindspot: String?
    let sources: [NewsSource]

    /// What the narrator reads. Older editions have no script, so fall back to the summary.
    var spokenText: String { narration ?? "\(headline). \(summary)" }

    var photos: [StoryImage] { images ?? (image.map { [$0] } ?? []) }
}

struct StoryImage: Codable, Hashable {
    let url: String
    let credit: String
    let articleUrl: String
    /// "news" for a photo from the reporting, "stock" for an illustrative stock photo.
    let kind: String?

    var isIllustrative: Bool { kind == "stock" }
    var isAIIllustration: Bool { kind == "ai" }

    var creditLine: String {
        if isAIIllustration { return "AI illustration" }
        return isIllustrative ? "Illustrative photo · \(credit)" : "Photo: \(credit)"
    }

    /// Full address: news photos are absolute, our own illustrations are relative to the website.
    var resolvedURL: URL? {
        url.hasPrefix("http") ? URL(string: url) : AppConfig.resolve(url)
    }
}

struct Perspective: Codable, Hashable, Identifiable {
    let viewpoint: String
    let heldBy: String
    var id: String { heldBy + "|" + viewpoint }
}

struct Coverage: Codable, Hashable {
    let left: Int
    let center: Int
    let right: Int
    var total: Int { left + center + right }
}

struct NewsSource: Codable, Hashable, Identifiable {
    let name: String
    let lean: String
    let region: String
    let title: String
    let url: String
    let published: String?
    var id: String { url }

    var leanLabel: String {
        switch lean {
        case "left": "Left"
        case "lean_left": "Leans left"
        case "center": "Center"
        case "lean_right": "Leans right"
        case "right": "Right"
        default: lean.capitalized
        }
    }

    /// left / center / right, matching Coverage.
    var leanBucket: String {
        switch lean {
        case "left", "lean_left": "left"
        case "right", "lean_right": "right"
        default: "center"
        }
    }
}

extension JSONDecoder {
    static let edition: JSONDecoder = {
        let decoder = JSONDecoder()
        decoder.keyDecodingStrategy = .convertFromSnakeCase
        return decoder
    }()
}

extension Edition {
    /// Identifies this edition for saved stories; there can be several editions a day.
    var key: String { editionId ?? date }

    /// When this edition was made.
    var generatedDate: Date? { ISO8601DateFormatter().date(from: generatedAt) }
}
