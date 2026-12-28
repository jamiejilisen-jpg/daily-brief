import SwiftUI

/// The dark look shared by the List, Saved and Settings screens (matching the feed).
enum Theme {
    static let card = Color.white.opacity(0.08)
    static let background = LinearGradient(
        colors: [Color(red: 0.07, green: 0.10, blue: 0.19), Color(red: 0.04, green: 0.045, blue: 0.065)],
        startPoint: .top, endPoint: .bottom)
}

extension View {
    /// Dark gradient behind a list or form, with a matching navigation bar.
    func themedScreen() -> some View {
        scrollContentBackground(.hidden)
            .background(Theme.background.ignoresSafeArea())
    }

    /// A row that is only its own card: no separator, no default row background.
    func cardRow() -> some View {
        listRowBackground(Color.clear)
            .listRowSeparator(.hidden)
            .listRowInsets(EdgeInsets(top: 5, leading: 16, bottom: 5, trailing: 16))
    }
}

/// "All · Sport · Markets": one chip per topic, `selection` nil means all.
struct TopicChips: View {
    let topics: [String]
    @Binding var selection: String?

    var body: some View {
        ScrollView(.horizontal, showsIndicators: false) {
            HStack(spacing: 8) {
                chip(Text("All"), isOn: selection == nil) { selection = nil }
                ForEach(topics, id: \.self) { topic in
                    chip(Text(verbatim: topic), isOn: selection == topic) { selection = topic }
                }
            }
            .padding(.horizontal, 16)
        }
    }

    private func chip(_ title: Text, isOn: Bool, action: @escaping () -> Void) -> some View {
        Button(action: action) {
            title
                .font(.subheadline.weight(.semibold))
                .padding(.horizontal, 14)
                .padding(.vertical, 8)
                .foregroundStyle(isOn ? Color.black : Color.white)
                .background(isOn ? Color.white : Theme.card, in: Capsule())
        }
        .buttonStyle(.plain)
        .accessibilityAddTraits(isOn ? .isSelected : [])
    }
}

/// The story's picture, or its topic colors when it has none.
struct StoryThumbnail: View {
    let story: Story

    var body: some View {
        TopicStyle.gradient(story.topicID)
            .overlay {
                if let url = story.photos.first?.resolvedURL {
                    AsyncImage(url: url) { phase in
                        if case .success(let image) = phase {
                            image.resizable().scaledToFill()
                        }
                    }
                }
            }
            .clipped()
            .accessibilityHidden(true)
    }
}

/// A story as a card. The lead card has a large picture on top.
struct StoryCard: View {
    let story: Story
    let topicTitle: String
    let detail: Text
    var isLead = false

    var body: some View {
        Group {
            if isLead {
                VStack(alignment: .leading, spacing: 0) {
                    StoryThumbnail(story: story)
                        .frame(height: 180)
                    text(headline: .title3.weight(.bold))
                        .padding(14)
                }
                .frame(maxWidth: .infinity, alignment: .leading)
            } else {
                HStack(spacing: 12) {
                    StoryThumbnail(story: story)
                        .frame(width: 80, height: 80)
                        .clipShape(RoundedRectangle(cornerRadius: 12))
                    text(headline: .subheadline.weight(.semibold))
                    Spacer(minLength: 0)
                }
                .padding(10)
            }
        }
        .background(Theme.card)
        .clipShape(RoundedRectangle(cornerRadius: 18))
        .contentShape(Rectangle())
        .accessibilityElement(children: .combine)
    }

    private func text(headline: Font) -> some View {
        VStack(alignment: .leading, spacing: 4) {
            Text(topicTitle.uppercased())
                .font(.caption2.weight(.bold))
                .tracking(0.8)
                .foregroundStyle(TopicStyle.accent(story.topicID))
            Text(story.headline)
                .font(headline)
                .multilineTextAlignment(.leading)
                .lineLimit(3)
            detail
                .font(.caption)
                .foregroundStyle(.secondary)
                .lineLimit(1)
        }
    }
}
