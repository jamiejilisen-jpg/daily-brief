import Foundation
import Observation

/// Loads the news: shows the cached latest edition instantly, then fetches the newest,
/// and loads earlier editions one at a time as the reader scrolls past the end.
@MainActor
@Observable
final class EditionStore {
    private(set) var edition: Edition?
    /// Earlier editions loaded so far, newest first.
    private(set) var older: [Edition] = []
    private(set) var isLoading = false
    private(set) var isLoadingOlder = false
    private(set) var errorMessage: String?

    private var olderIDs: [String] = []
    private var nextOlderIndex = 0

    private let cacheURL = FileManager.default
        .urls(for: .cachesDirectory, in: .userDomainMask)[0]
        .appendingPathComponent("edition.json")

    init() {
        edition = Self.decode(try? Data(contentsOf: cacheURL)) ?? Self.bundledSample()
    }

    /// The latest edition followed by the earlier ones loaded so far.
    var editions: [Edition] { [edition].compactMap { $0 } + older }

    /// Whether scrolling further down can load another earlier edition.
    var canLoadOlder: Bool {
        let withinLimit = AppConfig.maxEditionsInFeed.map { editions.count < $0 } ?? true
        return withinLimit && nextOlderIndex < olderIDs.count
    }

    func refresh() async {
        guard let url = AppConfig.editionURL else { return } // not configured yet: keep the sample
        guard !isLoading else { return }
        isLoading = true
        defer { isLoading = false }
        do {
            let data = try await Self.fetch(url)
            let latest = try JSONDecoder.edition.decode(Edition.self, from: data)
            if latest.key != edition?.key {
                // A new edition: the previous ones are reloaded from the archive as needed.
                older = []
                nextOlderIndex = 0
            }
            edition = latest
            try? data.write(to: cacheURL, options: .atomic)
            errorMessage = nil
        } catch {
            errorMessage = "Couldn't load the latest edition. Showing the last one saved."
        }
        await loadIndex()
    }

    /// Loads the next earlier edition from the archive.
    func loadOlder() async {
        guard canLoadOlder, !isLoadingOlder else { return }
        isLoadingOlder = true
        defer { isLoadingOlder = false }
        // Try the next archived edition; skip any that fail to load.
        while canLoadOlder {
            let id = olderIDs[nextOlderIndex]
            nextOlderIndex += 1
            guard let url = AppConfig.resolve("editions/\(id).json"),
                  let data = try? await Self.fetch(url),
                  let earlier = try? JSONDecoder.edition.decode(Edition.self, from: data),
                  !editions.contains(where: { $0.key == earlier.key })
            else { continue }
            older.append(earlier)
            return
        }
    }

    /// The list of archived editions, newest first, minus the one already showing.
    private func loadIndex() async {
        guard let url = AppConfig.resolve("editions/index.json"),
              let data = try? await Self.fetch(url),
              let index = try? JSONDecoder().decode(ArchiveIndex.self, from: data)
        else { return }
        let shown = Set(editions.map(\.key))
        let ids = (index.editions ?? index.dates ?? []).filter { $0 != edition?.key }
        olderIDs = ids
        // Keep the position after editions that are already loaded.
        nextOlderIndex = ids.firstIndex { id in !shown.contains(id) } ?? ids.count
    }

    private struct ArchiveIndex: Decodable {
        let editions: [String]?
        let dates: [String]? // older archive format
    }

    private static func fetch(_ url: URL) async throws -> Data {
        let request = URLRequest(url: url, cachePolicy: .reloadIgnoringLocalCacheData, timeoutInterval: 20)
        let (data, response) = try await URLSession.shared.data(for: request)
        guard let http = response as? HTTPURLResponse, http.statusCode == 200 else {
            throw URLError(.badServerResponse)
        }
        return data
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
