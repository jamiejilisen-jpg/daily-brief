import Foundation
import Observation

/// A story the reader saved. Keeps a full copy, because editions change every day.
struct SavedStory: Codable, Identifiable, Hashable {
    let story: Story
    let topicTitle: String
    let editionDate: String
    /// Which edition it came from ("2026-12-02-0531"); story ids repeat in every edition.
    let editionKey: String?
    let savedAt: Date

    var id: String { SavedStore.key(story, editionKey ?? editionDate) }
}

/// Saved stories, stored on this phone only.
@MainActor
@Observable
final class SavedStore {
    private(set) var items: [SavedStory] = []

    private let fileURL: URL = {
        let folder = FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0]
        try? FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
        return folder.appendingPathComponent("saved-stories.json")
    }()

    init() {
        if let data = try? Data(contentsOf: fileURL),
           let decoded = try? Self.decoder.decode([SavedStory].self, from: data) {
            items = decoded
        }
    }

    nonisolated static func key(_ story: Story, _ editionKey: String) -> String { "\(editionKey)/\(story.id)" }

    func isSaved(_ story: Story, editionKey: String) -> Bool {
        items.contains { $0.id == Self.key(story, editionKey) }
    }

    func toggle(_ story: Story, topicTitle: String, date: String, editionKey: String) {
        let key = Self.key(story, editionKey)
        if let index = items.firstIndex(where: { $0.id == key }) {
            items.remove(at: index)
        } else {
            let item = SavedStory(story: story, topicTitle: topicTitle, editionDate: date,
                                  editionKey: editionKey, savedAt: .now)
            items.insert(item, at: 0)
        }
        persist()
    }

    func remove(atOffsets offsets: IndexSet) {
        for index in offsets.sorted(by: >) where items.indices.contains(index) {
            items.remove(at: index)
        }
        persist()
    }

    func removeAll() {
        items.removeAll()
        persist()
    }

    private func persist() {
        guard let data = try? Self.encoder.encode(items) else { return }
        try? data.write(to: fileURL, options: .atomic)
    }

    // Stories are written back with the same snake_case keys the editions use.
    private static let encoder: JSONEncoder = {
        let encoder = JSONEncoder()
        encoder.keyEncodingStrategy = .convertToSnakeCase
        encoder.dateEncodingStrategy = .iso8601
        return encoder
    }()

    private static let decoder: JSONDecoder = {
        let decoder = JSONDecoder()
        decoder.keyDecodingStrategy = .convertFromSnakeCase
        decoder.dateDecodingStrategy = .iso8601
        return decoder
    }()
}
