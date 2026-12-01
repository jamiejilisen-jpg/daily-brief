import Foundation
import Observation

/// Loads today's edition: shows the cached copy instantly, then fetches the latest.
@MainActor
@Observable
final class EditionStore {
    private(set) var edition: Edition?
    private(set) var isLoading = false
    private(set) var errorMessage: String?

    private let cacheURL = FileManager.default
        .urls(for: .cachesDirectory, in: .userDomainMask)[0]
        .appendingPathComponent("edition.json")

    init() {
        edition = Self.decode(try? Data(contentsOf: cacheURL)) ?? Self.bundledSample()
    }

    func refresh() async {
        guard let url = AppConfig.editionURL else { return } // not configured yet: keep the sample
        guard !isLoading else { return }
        isLoading = true
        defer { isLoading = false }
        do {
            let request = URLRequest(url: url, cachePolicy: .reloadIgnoringLocalCacheData, timeoutInterval: 20)
            let (data, response) = try await URLSession.shared.data(for: request)
            guard let http = response as? HTTPURLResponse, http.statusCode == 200 else {
                throw URLError(.badServerResponse)
            }
            edition = try JSONDecoder.edition.decode(Edition.self, from: data)
            try? data.write(to: cacheURL, options: .atomic)
            errorMessage = nil
        } catch {
            errorMessage = "Couldn't load the latest edition. Showing the last one saved."
        }
    }

    private static func decode(_ data: Data?) -> Edition? {
        guard let data else { return nil }
        return try? JSONDecoder.edition.decode(Edition.self, from: data)
    }

    private static func bundledSample() -> Edition? {
        let url = Bundle.main.url(forResource: "sample-edition", withExtension: "json")
        return decode(url.flatMap { try? Data(contentsOf: $0) })
    }
}
