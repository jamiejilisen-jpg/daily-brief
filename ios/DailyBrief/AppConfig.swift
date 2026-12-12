import Foundation

enum AppConfig {
    /// Where the daily edition is published. After you enable GitHub Pages for your repo
    /// (Settings → Pages → Deploy from branch → main, folder /docs), this becomes
    /// https://<your-github-username>.github.io/<repo-name>/edition.json
    static let editionURLString = "https://jamiejilisen-jpg.github.io/daily-brief/edition.json"

    /// nil until the placeholder above is replaced; the app then shows the bundled sample.
    static var editionURL: URL? {
        editionURLString.contains("YOUR-GITHUB-USERNAME") ? nil : URL(string: editionURLString)
    }

    // MARK: Daily Brief Premium
    /// Off for the first public version: everything is free and no paywall is shown.
    /// Turn on once the subscriptions exist in App Store Connect (LAUNCH.md).
    static let premiumEnabled = false
    // Product IDs must match the subscriptions in App Store Connect (store/listing.md).
    static let premiumProductIDs = [
        "com.jamiejilisen.dailybrief.premium.monthly",
        "com.jamiejilisen.dailybrief.premium.yearly",
    ]
    /// Without Premium: how many editions can be read (the latest only).
    static let freeEditions = 1
    /// Without Premium: how many stories can be saved.
    static let freeSavedLimit = 5

    static let privacyURL = URL(string: "https://jamiejilisen-jpg.github.io/daily-brief/privacy.html")!
    static let termsURL = URL(string: "https://jamiejilisen-jpg.github.io/daily-brief/terms.html")!

    /// Turns a path from the edition (e.g. "audio/2026-12-01/markets-1.mp3") into a full URL.
    static func resolve(_ path: String) -> URL? {
        URL(string: path, relativeTo: editionURL)?.absoluteURL
    }
}
