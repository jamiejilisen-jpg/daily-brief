import SwiftUI

/// Saved stories, newest first, with topic chips and search. Swipe left to remove one.
struct SavedView: View {
    @Environment(SavedStore.self) private var saved
    @Environment(\.dismiss) private var dismiss
    @State private var topic: String?
    @State private var search = ""

    var body: some View {
        let topics = saved.items.reduce(into: [String]()) {
            if !$0.contains($1.topicTitle) { $0.append($1.topicTitle) }
        }
        // A removed story can take its topic with it: then show everything again.
        let selected = topic.flatMap { topics.contains($0) ? $0 : nil }
        let shown = saved.items.filter {
            (selected == nil || $0.topicTitle == selected)
                && (search.isEmpty || $0.story.headline.localizedStandardContains(search))
        }
        let weekAgo = Calendar.current.date(byAdding: .day, value: -7, to: .now) ?? .distantPast

        return NavigationStack {
            List {
                if !saved.items.isEmpty {
                    TopicChips(topics: topics, selection: $topic)
                        .listRowInsets(EdgeInsets(top: 4, leading: 0, bottom: 8, trailing: 0))
                        .listRowBackground(Color.clear)
                        .listRowSeparator(.hidden)
                    group(Text("This week"), shown.filter { $0.savedAt >= weekAgo })
                    group(Text("Earlier"), shown.filter { $0.savedAt < weekAgo })
                    if shown.isEmpty {
                        ContentUnavailableView.search(text: search)
                            .listRowBackground(Color.clear)
                            .listRowSeparator(.hidden)
                    }
                }
            }
            .listStyle(.plain)
            .themedScreen()
            .overlay {
                if saved.items.isEmpty {
                    ContentUnavailableView {
                        Label("No saved stories", systemImage: "bookmark")
                    } description: {
                        Text("Tap Save on a story to keep it here, even after the daily edition changes.")
                    }
                }
            }
            .searchable(text: $search, placement: .navigationBarDrawer(displayMode: .always),
                        prompt: Text("Search headlines"))
            .navigationTitle("Saved")
            .navigationDestination(for: SavedStory.self) { item in
                StoryDetailView(story: item.story, topicTitle: item.topicTitle)
            }
            .toolbar {
                ToolbarItem(placement: .confirmationAction) {
                    Button("Done") { dismiss() }
                }
            }
        }
        .preferredColorScheme(.dark)
    }

    @ViewBuilder
    private func group(_ title: Text, _ items: [SavedStory]) -> some View {
        if !items.isEmpty {
            title
                .font(.footnote.weight(.semibold))
                .foregroundStyle(.secondary)
                .cardRow()
            ForEach(items) { item in
                StoryCard(story: item.story, topicTitle: item.topicTitle, detail: savedOn(item.savedAt))
                    .overlay { NavigationLink(value: item) { EmptyView() }.opacity(0) }
                    .cardRow()
                    .swipeActions {
                        Button(role: .destructive) {
                            if let index = saved.items.firstIndex(where: { $0.id == item.id }) {
                                saved.remove(atOffsets: IndexSet(integer: index))
                            }
                        } label: {
                            Label("Remove", systemImage: "trash")
                        }
                    }
            }
        }
    }

    private func savedOn(_ date: Date) -> Text {
        if Calendar.current.isDateInToday(date) { return Text("Saved today") }
        if Calendar.current.isDateInYesterday(date) { return Text("Saved yesterday") }
        return Text("Saved \(date.formatted(date: .abbreviated, time: .omitted))")
    }
}
