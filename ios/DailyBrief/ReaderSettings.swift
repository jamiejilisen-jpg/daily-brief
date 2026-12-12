import Foundation

/// Reader settings, stored on the phone (UserDefaults, via @AppStorage in the views).
enum ReaderSettings {
    static let speedKey = "playbackSpeed"
    static let autoAdvanceKey = "autoAdvance"
    static let showCaptionsKey = "showCaptions"
    static let photoMotionKey = "photoMotion"
    /// Hides tabs and buttons so the feed can be screen-recorded for social media.
    static let recordingModeKey = "recordingMode"
    /// The recording option only appears after tapping the version number 5 times in Settings.
    static let recordingUnlockedKey = "recordingUnlocked"
    static let hiddenTopicsKey = "hiddenTopics"
    static let newsLanguageKey = "newsLanguage"
    static let newsRegionsKey = "newsRegions"
    /// Set after the first-launch language choice.
    static let welcomeDoneKey = "welcomeDone"

    /// News languages and regions the app offers.
    static let languages: [(code: String, name: String)] = [("en", "English"), ("nl", "Nederlands")]
    static let regions: [(id: String, name: String)] = [("intl", "International"), ("nl", "Netherlands")]

    /// First launch: Dutch iPhones get Dutch news in Dutch plus international news;
    /// everyone else gets international news in English.
    static var deviceIsDutch: Bool { Locale.current.language.languageCode?.identifier == "nl" }

    static func registerDefaults() {
        UserDefaults.standard.register(defaults: [
            newsLanguageKey: deviceIsDutch ? "nl" : "en",
            newsRegionsKey: deviceIsDutch ? "nl,intl" : "intl",
        ])
    }

    /// Dutch news is only published in Dutch.
    static func isAvailable(region: String, language: String) -> Bool {
        region != "nl" || language == "nl"
    }

    /// Enabled regions, home region first (Netherlands first when reading in Dutch).
    static func orderedRegions(_ stored: String, language: String) -> [String] {
        let enabled = Set(stored.split(separator: ",").map(String.init))
            .intersection(regions.map(\.id))
            .filter { isAvailable(region: $0, language: language) }
        let home = language == "nl" ? "nl" : "intl"
        let ordered = regions.map(\.id).filter(enabled.contains).sorted { $0 == home && $1 != home }
        return ordered.isEmpty ? ["intl"] : ordered
    }

    /// Channel folders on the website, e.g. ["nl/nl", "intl/nl"].
    static func channels(regions stored: String, language: String) -> [String] {
        orderedRegions(stored, language: language).map { "\($0)/\(language)" }
    }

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
