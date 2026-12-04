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

    /// How many editions someone can scroll through (the latest plus earlier ones).
    /// nil means no limit. Set a number later to keep older news for paying users.
    static let maxEditionsInFeed: Int? = nil

    /// Turns a path from the edition (e.g. "audio/2026-12-01/markets-1.mp3") into a full URL.
    static func resolve(_ path: String) -> URL? {
        URL(string: path, relativeTo: editionURL)?.absoluteURL
    }
}
