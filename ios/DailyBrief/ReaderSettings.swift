import Foundation

/// Reader settings, stored on the phone (UserDefaults, via @AppStorage in the views).
enum ReaderSettings {
    static let speedKey = "playbackSpeed"
    static let autoAdvanceKey = "autoAdvance"
    static let showCaptionsKey = "showCaptions"
    static let photoMotionKey = "photoMotion"
    static let hiddenTopicsKey = "hiddenTopics"

    /// Speeds offered in Settings; the speed button on a story cycles through `quickSpeeds`.
    static let speeds: [Double] = [0.75, 0.9, 1.0, 1.1, 1.25, 1.5]
    static let quickSpeeds: [Double] = [0.75, 1.0, 1.25, 1.5]

    static func speedLabel(_ speed: Double) -> String {
        String(format: "%g×", speed)
    }

    /// Topic ids the reader turned off, stored as "markets,tech".
    static func hiddenTopics(_ stored: String) -> Set<String> {
        Set(stored.split(separator: ",").map(String.init))
    }

    static func storeHiddenTopics(_ topics: Set<String>) -> String {
        topics.sorted().joined(separator: ",")
    }

    /// The speed saved on this phone (1× if never set).
    static var savedSpeed: Double {
        let value = UserDefaults.standard.double(forKey: speedKey)
        return value > 0 ? value : 1.0
    }
}
