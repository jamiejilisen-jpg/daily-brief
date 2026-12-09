import SwiftUI

/// Stories the reader saved, newest first. Swipe left to remove one.
struct SavedView: View {
    @Environment(SavedStore.self) private var saved
    @Environment(\.dismiss) private var dismiss

    var body: some View {
        NavigationStack {
            Group {
                if saved.items.isEmpty {
                    ContentUnavailableView {
                        Label("No saved stories", systemImage: "bookmark")
                    } description: {
                        Text("Tap Save on a story to keep it here, even after the daily edition changes.")
                    }
                } else {
                    List {
                        ForEach(saved.items) { item in
                            NavigationLink(value: item) {
                                SavedRow(item: item)
                            }
                        }
                        .onDelete { saved.remove(atOffsets: $0) }
                    }
                    .listStyle(.insetGrouped)
                }
            }
            .navigationTitle("Saved")
            .navigationDestination(for: SavedStory.self) { item in
                StoryDetailView(story: item.story, topicTitle: item.topicTitle)
            }
            .toolbar {
                ToolbarItem(placement: .confirmationAction) {
                    Button("Done") { dismiss() }
                }
                if !saved.items.isEmpty {
                    ToolbarItem(placement: .topBarLeading) { EditButton() }
                }
            }
        }
    }
}

private struct SavedRow: View {
    let item: SavedStory

    var body: some View {
        HStack(spacing: 12) {
            if let photo = item.story.photos.first, let url = photo.resolvedURL {
                AsyncImage(url: url) { phase in
                    if case .success(let image) = phase {
                        image.resizable().scaledToFill()
                    } else {
                        Color.secondary.opacity(0.15)
                    }
                }
                .frame(width: 64, height: 64)
                .clipShape(RoundedRectangle(cornerRadius: 10))
            }
            VStack(alignment: .leading, spacing: 4) {
                Text(item.story.headline)
                    .font(.subheadline.weight(.semibold))
                    .lineLimit(3)
                Text("\(item.topicTitle) · \(Formatting.longDate(item.editionDate))")
                    .font(.caption)
                    .foregroundStyle(.secondary)
                    .lineLimit(1)
            }
        }
        .padding(.vertical, 2)
    }
}
