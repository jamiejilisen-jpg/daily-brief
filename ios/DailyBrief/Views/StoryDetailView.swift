import SwiftUI

/// The full story behind a feed page, in the story's topic colors: key facts, perspectives,
/// framing, open questions, why it matters, coverage balance and sources.
struct StoryDetailView: View {
    let story: Story
    /// The topic's name in the story's language ("Sport NL", "Markets & Economy"...).
    var topicTitle: String? = nil

    private var topicID: String? { story.topicID }

    var body: some View {
        let accent = TopicStyle.accent(topicID)

        ScrollView {
            VStack(alignment: .leading, spacing: 16) {
                VStack(alignment: .leading, spacing: 10) {
                    HStack(spacing: 8) {
                        if let title = topicTitle ?? TopicStyle.title(topicID) {
                            Text(title.uppercased())
                                .font(.caption.weight(.bold))
                                .tracking(0.8)
                                .foregroundStyle(accent)
                        }
                        AILabel()
                    }
                    Text(story.headline)
                        .font(.title2.weight(.heavy))
                    Text(story.summary)
                        .font(.body)
                        .foregroundStyle(.white.opacity(0.9))
                }
                .padding(.bottom, 6)

                if !story.keyFacts.isEmpty {
                    DetailCard("Key facts", accent: accent) {
                        BulletList(items: story.keyFacts)
                    }
                }

                if !story.perspectives.isEmpty {
                    DetailCard("Perspectives", accent: accent) {
                        VStack(alignment: .leading, spacing: 12) {
                            ForEach(story.perspectives) { p in
                                VStack(alignment: .leading, spacing: 4) {
                                    Text(p.viewpoint)
                                    Text("— \(p.heldBy)")
                                        .font(.caption)
                                        .foregroundStyle(.white.opacity(0.65))
                                }
                            }
                        }
                    }
                }

                DetailCard("How outlets framed it", accent: accent) {
                    Text(story.framingNote)
                }

                if !story.unknowns.isEmpty {
                    DetailCard("Still unclear", accent: accent) {
                        BulletList(items: story.unknowns)
                    }
                }

                DetailCard("Why it matters", accent: accent) {
                    Text(story.whyItMatters)
                }

                DetailCard("Coverage balance", accent: accent) {
                    VStack(alignment: .leading, spacing: 10) {
                        CoverageBar(coverage: story.coverage)
                        HStack(spacing: 14) {
                            LegendItem(label: NSLocalizedString("Left", comment: ""), count: story.coverage.left, color: LeanColor.left)
                            LegendItem(label: NSLocalizedString("Center", comment: ""), count: story.coverage.center, color: LeanColor.center)
                            LegendItem(label: NSLocalizedString("Right", comment: ""), count: story.coverage.right, color: LeanColor.right)
                        }
                        .font(.caption)
                        if let blindspot = story.blindspot {
                            Label(blindspot, systemImage: "eye.trianglebadge.exclamationmark")
                                .font(.footnote)
                                .foregroundStyle(.orange)
                        }
                    }
                }

                DetailCard("Sources", accent: accent) {
                    VStack(alignment: .leading, spacing: 14) {
                        ForEach(story.sources) { SourceRow(source: $0) }
                    }
                }

                Text("This summary was written by AI from the sources above and may contain mistakes. Read the original reporting for full context.")
                    .font(.caption)
                    .foregroundStyle(.white.opacity(0.6))
                    .padding(.top, 4)
            }
            .foregroundStyle(.white)
            .padding()
        }
        .background(TopicStyle.gradient(topicID).ignoresSafeArea())
        .scrollContentBackground(.hidden)
        .toolbarBackground(.hidden, for: .navigationBar)
        .navigationBarTitleDisplayMode(.inline)
        .preferredColorScheme(.dark)
        .tint(.white)
    }
}

/// A section on a slightly lighter card, with its title in the topic's accent color.
private struct DetailCard<Content: View>: View {
    let title: String
    let accent: Color
    let content: Content

    init(_ title: String, accent: Color, @ViewBuilder content: () -> Content) {
        self.title = title
        self.accent = accent
        self.content = content()
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            Text(NSLocalizedString(title, comment: "details section").uppercased())
                .font(.caption.weight(.bold))
                .tracking(0.8)
                .foregroundStyle(accent)
            content
                .font(.callout)
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(16)
        .background(.white.opacity(0.1), in: RoundedRectangle(cornerRadius: 16))
    }
}

private struct BulletList: View {
    let items: [String]

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            ForEach(Array(items.enumerated()), id: \.offset) { _, item in
                HStack(alignment: .firstTextBaseline, spacing: 8) {
                    Text("•")
                    Text(item)
                }
            }
        }
    }
}

private struct LegendItem: View {
    let label: String
    let count: Int
    let color: Color

    var body: some View {
        HStack(spacing: 4) {
            Circle().fill(color).frame(width: 8, height: 8)
            Text("\(label) \(count)")
        }
    }
}

private struct SourceRow: View {
    let source: NewsSource

    var body: some View {
        let row = VStack(alignment: .leading, spacing: 4) {
            HStack(spacing: 6) {
                Text(source.name)
                    .font(.subheadline.weight(.semibold))
                Text(source.leanLabel)
                    .font(.caption2.weight(.medium))
                    .padding(.horizontal, 6)
                    .padding(.vertical, 2)
                    .background(LeanColor.forBucket(source.leanBucket).opacity(0.4), in: Capsule())
                Text(source.region)
                    .font(.caption2)
                    .foregroundStyle(.white.opacity(0.6))
            }
            HStack(alignment: .firstTextBaseline, spacing: 4) {
                Text(source.title)
                    .font(.footnote)
                    .multilineTextAlignment(.leading)
                Image(systemName: "arrow.up.right")
                    .font(.caption2)
                    .foregroundStyle(.white.opacity(0.6))
            }
        }
        .frame(maxWidth: .infinity, alignment: .leading)

        if let url = URL(string: source.url) {
            Link(destination: url) { row }
                .foregroundStyle(.white)
        } else {
            row
        }
    }
}
