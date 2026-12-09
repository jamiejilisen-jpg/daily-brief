import SwiftUI

/// Front page: date, topic picker, the day's overview and top stories.
struct EditionView: View {
    @Environment(EditionStore.self) private var store
    @State private var selectedTopicID = "markets"
    @State private var showingAbout = false

    var body: some View {
        NavigationStack {
            Group {
                if let edition = store.edition {
                    content(for: edition)
                } else {
                    ContentUnavailableView {
                        Label("No edition yet", systemImage: "newspaper")
                    } description: {
                        Text(store.errorMessage ?? "Today's brief hasn't been downloaded.")
                    } actions: {
                        Button("Try again") { Task { await store.refresh() } }
                    }
                }
            }
            .navigationTitle("Daily Brief")
            .navigationDestination(for: Story.self) { StoryDetailView(story: $0) }
            .toolbar {
                ToolbarItem(placement: .topBarTrailing) {
                    Button {
                        showingAbout = true
                    } label: {
                        Image(systemName: "info.circle")
                    }
                    .accessibilityLabel("About Daily Brief")
                }
            }
            .sheet(isPresented: $showingAbout) { AboutView(edition: store.edition) }
            .task { await store.refresh() }
        }
    }

    private func content(for edition: Edition) -> some View {
        let topic = edition.topics.first { $0.id == selectedTopicID } ?? edition.topics.first

        return List {
            Section {
                VStack(alignment: .leading, spacing: 6) {
                    Text(Formatting.longDate(edition.date))
                        .font(.subheadline.weight(.semibold))
                        .foregroundStyle(.secondary)
                    if edition.isSample {
                        Label("Sample content. Real news appears once your daily edition is set up.",
                              systemImage: "exclamationmark.triangle")
                            .font(.footnote)
                            .foregroundStyle(.orange)
                    }
                    if let error = store.errorMessage {
                        Label(error, systemImage: "wifi.exclamationmark")
                            .font(.footnote)
                            .foregroundStyle(.secondary)
                    }
                }
                Picker("Topic", selection: $selectedTopicID) {
                    ForEach(edition.topics) { Text($0.tabTitle).tag($0.id) }
                }
                .pickerStyle(.segmented)
            }

            if let topic {
                Section(topic.title) {
                    Text(topic.overview)
                        .font(.callout)
                }
                Section("Top stories") {
                    ForEach(topic.stories) { story in
                        NavigationLink(value: story) { StoryRow(story: story) }
                    }
                }
            }
        }
        .listStyle(.insetGrouped)
        .refreshable { await store.refresh() }
    }
}

struct StoryRow: View {
    let story: Story

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text(story.headline)
                .font(.headline)
            Text(story.summary)
                .font(.subheadline)
                .foregroundStyle(.secondary)
                .lineLimit(3)
            HStack(spacing: 8) {
                CoverageBar(coverage: story.coverage)
                    .frame(width: 64)
                Text(story.sources.count == 1 ? "1 source" : "\(story.sources.count) sources")
                    .font(.caption)
                    .foregroundStyle(.secondary)
                if story.blindspot != nil {
                    Image(systemName: "eye.trianglebadge.exclamationmark")
                        .font(.caption)
                        .foregroundStyle(.orange)
                        .accessibilityLabel("Coverage blindspot")
                }
            }
        }
        .padding(.vertical, 4)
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
