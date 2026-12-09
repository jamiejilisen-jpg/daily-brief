import Foundation
import Observation

/// One region in one language ("nl/nl", "intl/en"...): its latest edition, cached on the
/// phone, plus earlier editions loaded from its archive as the reader scrolls.
@MainActor
@Observable
final class ChannelFeed {
    let id: String // folder on the website, e.g. "nl/nl"
    private(set) var latest: Edition?
    private(set) var older: [Edition] = []
    private(set) var errorMessage: String?

    @ObservationIgnored private var olderIDs: [String] = []
    @ObservationIgnored private var nextOlderIndex = 0
    @ObservationIgnored private let cacheURL: URL

    init(id: String) {
        self.id = id
        cacheURL = FileManager.default.urls(for: .cachesDirectory, in: .userDomainMask)[0]
            .appendingPathComponent("edition-\(id.replacingOccurrences(of: "/", with: "-")).json")
        latest = EditionStore.decode(try? Data(contentsOf: cacheURL))
    }

    var canLoadOlder: Bool { nextOlderIndex < olderIDs.count }

    /// International English also exists at the site root (older app versions read it there).
    private var fallbackFolder: String? { id == "intl/en" ? "" : nil }

    func refresh() async {
        guard AppConfig.editionURL != nil else { return }
        do {
            let data = try await fetch("edition.json")
            let edition = try JSONDecoder.edition.decode(Edition.self, from: data)
            if edition.key != latest?.key {
                older = []
                nextOlderIndex = 0
            }
            latest = edition
            try? data.write(to: cacheURL, options: .atomic)
            errorMessage = nil
        } catch {
            errorMessage = "Couldn't load the latest edition. Showing the last one saved."
        }
        await loadIndex()
    }

    /// Loads the next earlier edition; skips any that fail to load.
    func loadOlder() async {
        while canLoadOlder {
            let editionID = olderIDs[nextOlderIndex]
            nextOlderIndex += 1
            guard let data = try? await fetch("editions/\(editionID).json"),
                  let earlier = try? JSONDecoder.edition.decode(Edition.self, from: data),
                  earlier.key != latest?.key, !older.contains(where: { $0.key == earlier.key })
            else { continue }
            older.append(earlier)
            return
        }
    }

    private func loadIndex() async {
        guard let data = try? await fetch("editions/index.json"),
              let index = try? JSONDecoder().decode(ArchiveIndex.self, from: data)
        else { return }
        let loaded = Set(older.map { $0.editionId ?? $0.date })
        let ids = (index.editions ?? index.dates ?? []).filter { $0 != latest?.editionId && $0 != latest?.date }
        olderIDs = ids
        nextOlderIndex = ids.firstIndex { !loaded.contains($0) } ?? ids.count
    }

    /// Fetches a file from this channel's folder (falling back to the site root for intl/en).
    private func fetch(_ file: String) async throws -> Data {
        do {
            return try await EditionStore.download("\(id)/\(file)")
        } catch {
            guard let fallbackFolder else { throw error }
            return try await EditionStore.download(fallbackFolder.isEmpty ? file : "\(fallbackFolder)/\(file)")
        }
    }

    private struct ArchiveIndex: Decodable {
        let editions: [String]?
        let dates: [String]? // older archive format
    }
}

/// The news the reader follows: one channel per enabled region, in the chosen language.
@MainActor
@Observable
final class EditionStore {
    private(set) var channels: [ChannelFeed] = []
    private(set) var isLoading = false
    private(set) var isLoadingOlder = false

    init() {
        ReaderSettings.registerDefaults()
        let defaults = UserDefaults.standard
        configure(language: defaults.string(forKey: ReaderSettings.newsLanguageKey) ?? "en",
                  regions: defaults.string(forKey: ReaderSettings.newsRegionsKey) ?? "intl",
                  refreshNow: false)
        if channels.allSatisfy({ $0.latest == nil }), let sample = Self.bundledSample() {
            sampleEdition = sample
        }
    }

    /// Shown only before anything has been downloaded (bundled with the app).
    private(set) var sampleEdition: Edition?

    /// Applies the reader's language and region choice. Channels that stay keep their data.
    func configure(language: String, regions: String, refreshNow: Bool = true) {
        let wanted = ReaderSettings.channels(regions: regions, language: language)
        guard wanted != channels.map(\.id) else { return }
        channels = wanted.map { id in channels.first { $0.id == id } ?? ChannelFeed(id: id) }
        if refreshNow { Task { await refresh() } }
    }

    /// The first channel's latest edition (for the "Updated" label and About).
    var edition: Edition? { channels.lazy.compactMap(\.latest).first ?? sampleEdition }

    /// Latest editions of all channels.
    var latestEditions: [Edition] {
        let latest = channels.compactMap(\.latest)
        return latest.isEmpty ? [sampleEdition].compactMap { $0 } : latest
    }

    /// Feed order: every channel's latest edition, then their earlier editions round by round.
    var editions: [Edition] {
        var result = latestEditions
        let depth = channels.map(\.older.count).max() ?? 0
        for round in 0..<depth {
            for channel in channels where round < channel.older.count {
                result.append(channel.older[round])
            }
        }
        return result
    }

    var canLoadOlder: Bool { channels.contains { $0.canLoadOlder } }

    var errorMessage: String? { channels.compactMap(\.errorMessage).first }

    func refresh() async {
        guard !isLoading else { return }
        isLoading = true
        defer { isLoading = false }
        await withTaskGroup(of: Void.self) { group in
            for channel in channels {
                group.addTask { await channel.refresh() }
            }
        }
        if channels.contains(where: { $0.latest != nil }) { sampleEdition = nil }
    }

    /// Loads one more earlier edition for every channel that has one.
    func loadOlder() async {
        guard canLoadOlder, !isLoadingOlder else { return }
        isLoadingOlder = true
        defer { isLoadingOlder = false }
        await withTaskGroup(of: Void.self) { group in
            for channel in channels where channel.canLoadOlder {
                group.addTask { await channel.loadOlder() }
            }
        }
    }

    static func download(_ path: String) async throws -> Data {
        guard let url = AppConfig.resolve(path) else { throw URLError(.badURL) }
        let request = URLRequest(url: url, cachePolicy: .reloadIgnoringLocalCacheData, timeoutInterval: 20)
        let (data, response) = try await URLSession.shared.data(for: request)
        guard let http = response as? HTTPURLResponse, http.statusCode == 200 else {
            throw URLError(.badServerResponse)
        }
        return data
    }

    static func decode(_ data: Data?) -> Edition? {
        guard let data else { return nil }
        return try? JSONDecoder.edition.decode(Edition.self, from: data)
    }

    private static func bundledSample() -> Edition? {
        let url = Bundle.main.url(forResource: "sample-edition", withExtension: "json")
        return decode(url.flatMap { try? Data(contentsOf: $0) })
    }
}
