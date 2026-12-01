import Foundation

// Mirrors the JSON written by backend/generate.py (snake_case keys are converted automatically).

struct Edition: Codable, Hashable {
    let date: String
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

    var resolvedURL: URL? { AppConfig.resolve(url) }
}

struct Topic: Codable, Hashable, Identifiable {
    let id: String
    let title: String
    let overview: String
    let introNarration: String?
    let introAudio: AudioClip?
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
    let audio: AudioClip?
    let coverage: Coverage
    let blindspot: String?
    let sources: [NewsSource]

    /// What the narrator reads. Older editions have no script, so fall back to the summary.
    var spokenText: String { narration ?? "\(headline). \(summary)" }
}

struct StoryImage: Codable, Hashable {
    let url: String
    let credit: String
    let articleUrl: String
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
