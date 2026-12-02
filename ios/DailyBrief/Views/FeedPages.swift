import SwiftUI

// MARK: - Topic look

enum TopicStyle {
    static func colors(_ topicID: String?) -> [Color] {
        switch topicID {
        case "markets": [Color(red: 0.02, green: 0.30, blue: 0.27), Color(red: 0.05, green: 0.12, blue: 0.20)]
        case "world": [Color(red: 0.10, green: 0.16, blue: 0.45), Color(red: 0.04, green: 0.06, blue: 0.18)]
        case "tech": [Color(red: 0.33, green: 0.10, blue: 0.45), Color(red: 0.08, green: 0.05, blue: 0.20)]
        default: [Color(white: 0.2), Color(white: 0.05)]
        }
    }

    static func symbol(_ topicID: String?) -> String {
        switch topicID {
        case "markets": "chart.line.uptrend.xyaxis"
        case "world": "globe.europe.africa.fill"
        case "tech": "cpu"
        default: "newspaper"
        }
    }

    static func gradient(_ topicID: String?) -> LinearGradient {
        LinearGradient(colors: colors(topicID), startPoint: .topLeading, endPoint: .bottomTrailing)
    }
}

// MARK: - Pages

struct IntroPage: View {
    let topic: Topic
    let date: String
    let editionLabel: String?
    let caption: CaptionLine

    var body: some View {
        ZStack {
            TopicStyle.gradient(topic.id)
            Image(systemName: TopicStyle.symbol(topic.id))
                .font(.system(size: 260, weight: .thin))
                .foregroundStyle(.white.opacity(0.07))
                .offset(x: 90, y: -120)
            if let image = topic.image {
                PhotoLayer(image: image)
                // Tint with the topic colour so the title stays readable on any photo.
                LinearGradient(colors: TopicStyle.colors(topic.id).map { $0.opacity(0.82) },
                               startPoint: .top, endPoint: .bottom)
            }

            VStack(alignment: .leading, spacing: 16) {
                Spacer()
                Text([Formatting.longDate(date), editionLabel].compactMap { $0 }.joined(separator: " · ").uppercased())
                    .font(.caption.weight(.semibold))
                    .foregroundStyle(.white.opacity(0.7))
                Text(topic.title)
                    .font(.system(size: 40, weight: .heavy, design: .rounded))
                Text(topic.overview)
                    .font(.title3)
                    .foregroundStyle(.white.opacity(0.9))
                Label("\(topic.stories.count) stories · about \(topic.listeningMinutes) min",
                      systemImage: "headphones")
                    .font(.subheadline.weight(.medium))
                    .foregroundStyle(.white.opacity(0.75))
                Spacer()
                CaptionBar(caption: caption)
                Label("Swipe up for the next story", systemImage: "chevron.up")
                    .font(.caption)
                    .foregroundStyle(.white.opacity(0.6))
                    .frame(maxWidth: .infinity)
            }
            .foregroundStyle(.white)
            .padding(.horizontal, 22)
            .padding(.top, 120)
            .padding(.bottom, 44)
        }
    }
}

struct StoryPage: View {
    let story: Story
    let topicID: String
    let position: String
    let caption: CaptionLine
    let isActive: Bool
    let isPaused: Bool
    let isSaved: Bool
    let rate: Float
    let onTogglePause: () -> Void
    let onCycleRate: () -> Void
    let onToggleSave: () -> Void
    let onShowDetails: () -> Void

    @State private var shownPhoto: StoryImage?

    var body: some View {
        ZStack(alignment: .bottom) {
            StoryBackground(story: story, topicID: topicID, isActive: isActive, shown: $shownPhoto)
                .contentShape(Rectangle())
                .onTapGesture(perform: onTogglePause)

            // Darken the bottom so text stays readable on any photo.
            LinearGradient(colors: [.clear, .black.opacity(0.55), .black.opacity(0.92)],
                           startPoint: .init(x: 0.5, y: 0.35), endPoint: .bottom)
                .allowsHitTesting(false)

            if isPaused {
                Image(systemName: "play.fill")
                    .font(.system(size: 64))
                    .foregroundStyle(.white.opacity(0.8))
                    .frame(maxWidth: .infinity, maxHeight: .infinity)
                    .allowsHitTesting(false)
            }

            HStack(alignment: .bottom, spacing: 12) {
                VStack(alignment: .leading, spacing: 10) {
                    MetaRow(story: story, position: position, shown: shownPhoto)
                    Text(story.headline)
                        .font(.title3.weight(.bold))
                        .fixedSize(horizontal: false, vertical: true)
                    CoverageRow(story: story)
                    CaptionBar(caption: caption)
                }
                ActionRail(
                    story: story,
                    isPaused: isPaused,
                    isSaved: isSaved,
                    rate: rate,
                    onTogglePause: onTogglePause,
                    onCycleRate: onCycleRate,
                    onToggleSave: onToggleSave,
                    onShowDetails: onShowDetails
                )
            }
            .foregroundStyle(.white)
            .padding(.horizontal, 16)
            .padding(.bottom, 40)
        }
    }
}

struct EndPage: View {
    let onRestart: () -> Void

    var body: some View {
        ZStack {
            TopicStyle.gradient(nil)
            VStack(spacing: 18) {
                Image(systemName: "checkmark.seal.fill")
                    .font(.system(size: 64))
                Text("You're up to date")
                    .font(.title.bold())
                Text("A new Daily Brief arrives every morning.")
                    .foregroundStyle(.white.opacity(0.75))
                Button(action: onRestart) {
                    Label("Start over", systemImage: "arrow.counterclockwise")
                        .padding(.horizontal, 18)
                        .padding(.vertical, 10)
                        .background(.white.opacity(0.15), in: Capsule())
                }
            }
            .foregroundStyle(.white)
        }
    }
}

// MARK: - Background: news photo, or a designed card when there is none

private struct StoryBackground: View {
    let story: Story
    let topicID: String
    let isActive: Bool
    @Binding var shown: StoryImage?

    var body: some View {
        GeometryReader { geo in
            ZStack {
                DesignedCard(story: story, topicID: topicID)
                StoryGallery(photos: story.photos, isActive: isActive, shown: $shown)
            }
            .frame(width: geo.size.width, height: geo.size.height)
        }
    }
}

/// A full-screen photo that fades in once loaded; shows nothing if it fails to load.
private struct PhotoLayer: View {
    let image: StoryImage

    var body: some View {
        GeometryReader { geo in
            if let url = URL(string: image.url) {
                AsyncImage(url: url, transaction: Transaction(animation: .easeIn(duration: 0.3))) { phase in
                    if case .success(let picture) = phase {
                        picture
                            .resizable()
                            .scaledToFill()
                            .frame(width: geo.size.width, height: geo.size.height)
                            .clipped()
                    }
                }
            }
        }
    }
}

private struct DesignedCard: View {
    let story: Story
    let topicID: String

    var body: some View {
        ZStack {
            TopicStyle.gradient(topicID)
            Image(systemName: TopicStyle.symbol(topicID))
                .font(.system(size: 300, weight: .ultraLight))
                .foregroundStyle(.white.opacity(0.06))
                .offset(x: 100, y: -160)

            VStack(alignment: .leading, spacing: 10) {
                if let location = story.location {
                    Label(location, systemImage: "mappin.and.ellipse")
                        .font(.headline)
                        .foregroundStyle(.white.opacity(0.85))
                }
                if let figure = story.keyFigure {
                    Text(figure)
                        .font(.system(size: 76, weight: .heavy, design: .rounded))
                        .minimumScaleFactor(0.5)
                        .lineLimit(1)
                    if let label = story.keyFigureLabel {
                        Text(label.uppercased())
                            .font(.subheadline.weight(.semibold))
                            .foregroundStyle(.white.opacity(0.75))
                    }
                }
            }
            .foregroundStyle(.white)
            .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .topLeading)
            .padding(.horizontal, 24)
            .padding(.top, 140)
        }
    }
}

// MARK: - Overlays

private struct MetaRow: View {
    let story: Story
    let position: String
    let shown: StoryImage?

    var body: some View {
        HStack(spacing: 8) {
            Text(position)
                .font(.caption.weight(.bold))
                .padding(.horizontal, 7)
                .padding(.vertical, 3)
                .background(.white.opacity(0.2), in: Capsule())
            if shown != nil, let figure = story.keyFigure {
                // The designed card shows the key number; on a photo, show it as a chip.
                Text(figure)
                    .font(.caption.weight(.bold))
                    .padding(.horizontal, 7)
                    .padding(.vertical, 3)
                    .background(.white.opacity(0.2), in: Capsule())
            }
            if let shown {
                if story.photos.count > 1 {
                    PhotoDots(count: story.photos.count, current: story.photos.firstIndex(of: shown) ?? 0)
                }
                Text(shown.creditLine)
                    .font(.caption2)
                    .foregroundStyle(.white.opacity(0.7))
                    .lineLimit(1)
            }
        }
    }
}

/// Which of the story's photos is showing, e.g. ● ○ ○
private struct PhotoDots: View {
    let count: Int
    let current: Int

    var body: some View {
        HStack(spacing: 3) {
            ForEach(0..<count, id: \.self) { i in
                Circle()
                    .fill(.white.opacity(i == current ? 0.95 : 0.4))
                    .frame(width: 5, height: 5)
            }
        }
        .accessibilityLabel("Photo \(current + 1) of \(count)")
    }
}

private struct CoverageRow: View {
    let story: Story

    var body: some View {
        HStack(spacing: 8) {
            CoverageBar(coverage: story.coverage)
                .frame(width: 70)
            Text("\(story.coverage.left) left · \(story.coverage.center) center · \(story.coverage.right) right")
                .font(.caption2)
                .foregroundStyle(.white.opacity(0.75))
            if story.blindspot != nil {
                Image(systemName: "eye.trianglebadge.exclamationmark")
                    .font(.caption)
                    .foregroundStyle(.orange)
                    .accessibilityLabel(story.blindspot ?? "Coverage blindspot")
            }
        }
    }
}

/// The sentence being read, with the current word highlighted.
struct CaptionBar: View {
    let caption: CaptionLine

    var body: some View {
        (Text(caption.before) + Text(caption.word).foregroundStyle(.yellow).bold() + Text(caption.after))
            .font(.callout.weight(.medium))
            .foregroundStyle(.white)
            .lineLimit(4)
            .frame(maxWidth: .infinity, alignment: .leading)
            .padding(12)
            .background(.black.opacity(0.45), in: RoundedRectangle(cornerRadius: 12))
            .animation(nil, value: caption)
            .accessibilityHidden(true) // VoiceOver users hear the narration itself
    }
}

private struct ActionRail: View {
    let story: Story
    let isPaused: Bool
    let isSaved: Bool
    let rate: Float
    let onTogglePause: () -> Void
    let onCycleRate: () -> Void
    let onToggleSave: () -> Void
    let onShowDetails: () -> Void

    var body: some View {
        VStack(spacing: 18) {
            RailButton(symbol: isPaused ? "play.fill" : "pause.fill",
                       label: isPaused ? "Play" : "Pause",
                       action: onTogglePause)
            RailButton(symbol: "gauge.with.dots.needle.67percent",
                       label: rate == 1 ? "1×" : String(format: "%g×", Double(rate)),
                       action: onCycleRate)
            RailButton(symbol: isSaved ? "bookmark.fill" : "bookmark",
                       label: isSaved ? "Saved" : "Save",
                       action: onToggleSave)
            RailButton(symbol: "text.magnifyingglass", label: "Details", action: onShowDetails)
            if let first = story.sources.first, let url = URL(string: first.url) {
                ShareLink(item: url, subject: Text(story.headline)) {
                    RailIcon(symbol: "square.and.arrow.up", label: "Share")
                }
            }
        }
    }
}

private struct RailButton: View {
    let symbol: String
    let label: String
    let action: () -> Void

    var body: some View {
        Button(action: action) { RailIcon(symbol: symbol, label: label) }
            .accessibilityLabel(label)
    }
}

private struct RailIcon: View {
    let symbol: String
    let label: String

    var body: some View {
        VStack(spacing: 4) {
            Image(systemName: symbol)
                .font(.title3)
                .frame(width: 46, height: 46)
                .background(.white.opacity(0.18), in: Circle())
            Text(label)
                .font(.caption2.weight(.semibold))
        }
        .foregroundStyle(.white)
    }
}
