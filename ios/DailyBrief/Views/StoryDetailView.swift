import SwiftUI

struct StoryDetailView: View {
    let story: Story

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 24) {
                VStack(alignment: .leading, spacing: 10) {
                    Text(story.headline)
                        .font(.title2.bold())
                    Text(story.summary)
                        .font(.body)
                }

                if !story.keyFacts.isEmpty {
                    DetailSection("Key facts", systemImage: "checkmark.seal") {
                        BulletList(items: story.keyFacts)
                    }
                }

                if !story.perspectives.isEmpty {
                    DetailSection("Perspectives", systemImage: "person.2") {
                        VStack(alignment: .leading, spacing: 10) {
                            ForEach(story.perspectives) { p in
                                VStack(alignment: .leading, spacing: 4) {
                                    Text(p.viewpoint)
                                    Text(p.heldBy)
                                        .font(.caption)
                                        .foregroundStyle(.secondary)
                                }
                                .frame(maxWidth: .infinity, alignment: .leading)
                                .padding(12)
                                .background(.quaternary.opacity(0.5), in: RoundedRectangle(cornerRadius: 10))
                            }
                        }
                    }
                }

                DetailSection("How outlets framed it", systemImage: "text.magnifyingglass") {
                    Text(story.framingNote)
                }

                if !story.unknowns.isEmpty {
                    DetailSection("Still unclear", systemImage: "questionmark.circle") {
                        BulletList(items: story.unknowns)
                    }
                }

                DetailSection("Why it matters", systemImage: "arrow.triangle.branch") {
                    Text(story.whyItMatters)
                }

                DetailSection("Coverage balance", systemImage: "chart.bar") {
                    VStack(alignment: .leading, spacing: 8) {
                        CoverageBar(coverage: story.coverage)
                        HStack(spacing: 14) {
                            LegendItem(label: "Left", count: story.coverage.left, color: LeanColor.left)
                            LegendItem(label: "Center", count: story.coverage.center, color: LeanColor.center)
                            LegendItem(label: "Right", count: story.coverage.right, color: LeanColor.right)
                        }
                        .font(.caption)
                        if let blindspot = story.blindspot {
                            Label(blindspot, systemImage: "eye.trianglebadge.exclamationmark")
                                .font(.footnote)
                                .foregroundStyle(.orange)
                        }
                    }
                }

                DetailSection("Sources", systemImage: "link") {
                    VStack(alignment: .leading, spacing: 12) {
                        ForEach(story.sources) { SourceRow(source: $0) }
                    }
                }

                Text("This summary was written by AI from the sources above and may contain mistakes. Read the original reporting for full context.")
                    .font(.caption)
                    .foregroundStyle(.secondary)
            }
            .padding()
        }
        .navigationBarTitleDisplayMode(.inline)
    }
}

private struct DetailSection<Content: View>: View {
    let title: String
    let systemImage: String
    let content: Content

    init(_ title: String, systemImage: String, @ViewBuilder content: () -> Content) {
        self.title = title
        self.systemImage = systemImage
        self.content = content()
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            Label(title, systemImage: systemImage)
                .font(.subheadline.weight(.semibold))
                .foregroundStyle(.secondary)
            content
        }
        .frame(maxWidth: .infinity, alignment: .leading)
    }
}

private struct BulletList: View {
    let items: [String]

    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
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
                    .background(LeanColor.forBucket(source.leanBucket).opacity(0.25), in: Capsule())
                Text(source.region)
                    .font(.caption2)
                    .foregroundStyle(.secondary)
            }
            Text(source.title)
                .font(.footnote)
                .foregroundStyle(.primary)
                .multilineTextAlignment(.leading)
        }
        .frame(maxWidth: .infinity, alignment: .leading)

        if let url = URL(string: source.url) {
            Link(destination: url) { row }
                .tint(.primary)
        } else {
            row
        }
    }
}
