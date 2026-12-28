import SwiftUI

/// The "List" screen: every story of the latest editions, with topic chips and search.
struct EditionView: View {
    @Environment(EditionStore.self) private var store
    @Environment(SavedStore.self) private var saved
    @Environment(\.dismiss) private var dismiss
    @AppStorage(ReaderSettings.hiddenTopicsKey) private var hiddenTopicsStored = ""
    @State private var topic: String?
    @State private var search = ""

    private struct Entry: Identifiable, Hashable {
        let story: Story
        let tab: String
        let topicTitle: String
        let date: String
        let editionKey: String
        var id: String { "\(editionKey)/\(story.id)" }
    }

    var body: some View {
        let all = entries
        let tabs = all.reduce(into: [String]()) { if !$0.contains($1.tab) { $0.append($1.tab) } }
        let shown = all.filter {
            (topic == nil || $0.tab == topic)
                && (search.isEmpty || $0.story.headline.localizedStandardContains(search))
        }

        return NavigationStack {
            List {
                TopicChips(topics: tabs, selection: $topic)
                    .listRowInsets(EdgeInsets(top: 4, leading: 0, bottom: 8, trailing: 0))
                    .listRowBackground(Color.clear)
                    .listRowSeparator(.hidden)

                if let edition = store.edition {
                    Text(verbatim: [edition.editionLabel, Formatting.longDate(edition.date)]
                        .compactMap { $0 }.joined(separator: " · "))
                        .font(.footnote.weight(.semibold))
                        .foregroundStyle(.secondary)
                        .cardRow()
                    if edition.isSample {
                        Label("Sample content. Real news appears once your daily edition is set up.",
                              systemImage: "exclamationmark.triangle")
                            .font(.footnote)
                            .foregroundStyle(.orange)
                            .cardRow()
                    }
                }
                if let error = store.errorMessage {
                    Label(error, systemImage: "wifi.exclamationmark")
                        .font(.footnote)
                        .foregroundStyle(.secondary)
                        .cardRow()
                }

                ForEach(shown) { entry in
                    StoryCard(story: entry.story, topicTitle: entry.topicTitle,
                              detail: detail(entry.story), isLead: entry.id == shown.first?.id)
                        // An invisible link keeps the card free of the list's arrow.
                        .overlay { NavigationLink(value: entry) { EmptyView() }.opacity(0) }
                        .cardRow()
                }

                if shown.isEmpty && !all.isEmpty {
                    ContentUnavailableView.search(text: search)
                        .listRowBackground(Color.clear)
                        .listRowSeparator(.hidden)
                }
            }
            .listStyle(.plain)
            .themedScreen()
            .overlay {
                if all.isEmpty {
                    ContentUnavailableView {
                        Label("No edition yet", systemImage: "newspaper")
                    } actions: {
                        Button("Try again") { Task { await store.refresh() } }
                    }
                }
            }
            .searchable(text: $search, placement: .navigationBarDrawer(displayMode: .always),
                        prompt: Text("Search headlines"))
            .refreshable { await store.refresh() }
            .navigationTitle("Today")
            .navigationDestination(for: Entry.self) { entry in
                StoryDetailView(story: entry.story, topicTitle: entry.topicTitle)
                    .toolbar {
                        ToolbarItem(placement: .topBarTrailing) {
                            let isSaved = saved.isSaved(entry.story, editionKey: entry.editionKey)
                            Button {
                                saved.toggle(entry.story, topicTitle: entry.topicTitle,
                                             date: entry.date, editionKey: entry.editionKey)
                            } label: {
                                Label(isSaved ? "Saved" : "Save",
                                      systemImage: isSaved ? "bookmark.fill" : "bookmark")
                            }
                        }
                    }
            }
            .toolbar {
                ToolbarItem(placement: .confirmationAction) {
                    Button("Done") { dismiss() }
                }
            }
        }
        .preferredColorScheme(.dark)
    }

    /// Latest editions of every region the reader follows; topics with the same tab label
    /// (Dutch and international sport) end up next to each other.
    private var entries: [Entry] {
        let hidden = ReaderSettings.hiddenTopics(hiddenTopicsStored)
        var result: [Entry] = []
        for edition in store.latestEditions {
            for topic in edition.topics where !hidden.contains(topic.id) {
                result += topic.stories.map {
                    Entry(story: $0, tab: topic.tabTitle, topicTitle: topic.title,
                          date: edition.date, editionKey: edition.key)
                }
            }
        }
        let tabs = result.map(\.tab)
        return result.enumerated()
            .sorted { a, b in
                let x = tabs.firstIndex(of: a.element.tab) ?? 0, y = tabs.firstIndex(of: b.element.tab) ?? 0
                return x == y ? a.offset < b.offset : x < y
            }
            .map(\.element)
    }

    private func detail(_ story: Story) -> Text {
        let minutes = max(1, Int(((story.audio?.duration ?? 60) / 60).rounded()))
        let sources = story.sources.count == 1 ? Text("1 source") : Text("\(story.sources.count) sources")
        return Text(verbatim: "\(minutes) min · ") + sources
    }
}

enum Formatting {
    static func longDate(_ isoDay: String) -> String {
        let parser = DateFormatter()
        parser.locale = Locale(identifier: "en_US_POSIX")
        parser.timeZone = TimeZone(identifier: "UTC")
        parser.dateFormat = "yyyy-MM-dd"
        guard let date = parser.date(from: isoDay) else { return isoDay }
        var style = Date.FormatStyle(date: .complete, time: .omitted)
        style.timeZone = TimeZone(identifier: "UTC")!
        return date.formatted(style)
    }

    static func timestamp(_ iso: String) -> String {
        guard let date = ISO8601DateFormatter().date(from: iso) else { return iso }
        return date.formatted(date: .abbreviated, time: .shortened)
    }
}
