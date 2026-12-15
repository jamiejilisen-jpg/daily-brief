import SwiftUI

// MARK: - Topic look

enum TopicStyle {
    /// Topics share a look by kind: "nl-sport" looks like "sport", "nl-economy" like "markets".
    static func kind(_ topicID: String?) -> String? {
        guard let id = topicID else { return nil }
        if id.contains("sport") { return "sport" }
        if id.contains("economy") || id == "markets" { return "markets" }
        if id.contains("politics") { return "politics" }
        if id == "nl-news" || id == "general" { return "general" }
        return id
    }

    static func colors(_ topicID: String?) -> [Color] {
        switch kind(topicID) {
        case "markets": [Color(red: 0.02, green: 0.30, blue: 0.27), Color(red: 0.05, green: 0.12, blue: 0.20)]
        case "world": [Color(red: 0.10, green: 0.16, blue: 0.45), Color(red: 0.04, green: 0.06, blue: 0.18)]
        case "tech": [Color(red: 0.33, green: 0.10, blue: 0.45), Color(red: 0.08, green: 0.05, blue: 0.20)]
        case "sport": [Color(red: 0.50, green: 0.12, blue: 0.12), Color(red: 0.14, green: 0.04, blue: 0.06)]
        case "general": [Color(red: 0.55, green: 0.28, blue: 0.04), Color(red: 0.14, green: 0.07, blue: 0.03)]
        case "politics": [Color(red: 0.12, green: 0.30, blue: 0.42), Color(red: 0.04, green: 0.08, blue: 0.14)]
        default: [Color(white: 0.2), Color(white: 0.05)]
        }
    }

    static func symbol(_ topicID: String?) -> String {
        switch kind(topicID) {
        case "markets": "chart.line.uptrend.xyaxis"
        case "world": "globe.europe.africa.fill"
        case "tech": "cpu"
        case "sport": "sportscourt"
        case "general": "newspaper.fill"
        case "politics": "building.columns"
        default: "newspaper"
        }
    }

    /// A light tint of the topic color, for labels on the topic background.
    static func accent(_ topicID: String?) -> Color {
        switch kind(topicID) {
        case "markets": Color(red: 0.55, green: 0.92, blue: 0.82)
        case "world": Color(red: 0.70, green: 0.76, blue: 1.0)
        case "tech": Color(red: 0.86, green: 0.72, blue: 1.0)
        case "sport": Color(red: 1.0, green: 0.68, blue: 0.62)
        case "general": Color(red: 1.0, green: 0.78, blue: 0.48)
        case "politics": Color(red: 0.62, green: 0.86, blue: 1.0)
        default: Color.white.opacity(0.75)
        }
    }

    /// English fallback titles, for saved stories from before topics carried their own.
    static func title(_ topicID: String?) -> String? {
        switch topicID {
        case "general": "General"
        case "politics": "Politics"
        case "markets": "Markets"
        case "world": "World"
        case "tech": "Tech"
        case "sport": "Sport"
        case "nl-news": "Algemeen"
        case "nl-politics": "Politiek"
        case "nl-economy": "Markten"
        case "nl-sport": "Sport"
        default: nil
        }
    }

    static func gradient(_ topicID: String?) -> LinearGradient {
        LinearGradient(colors: colors(topicID), startPoint: .topLeading, endPoint: .bottomTrailing)
    }
}

// MARK: - Pages

struct StoryPage: View {
    let story: Story
    let topicID: String
    let position: String
    /// "Midday edition · 3 Dec" on stories from earlier editions.
    let editionBadge: String?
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
    @AppStorage(CaptionStyle.storageKey) private var captionStyle: CaptionStyle = .standard
    @AppStorage(ReaderSettings.showCaptionsKey) private var showCaptions = true
    @AppStorage(ReaderSettings.recordingModeKey) private var recordingMode = false

    var body: some View {
        ZStack(alignment: .bottom) {
            StoryBackground(story: story, topicID: topicID, isActive: isActive, shown: $shownPhoto)
                .contentShape(Rectangle())
                // Recording mode: press and hold to bring the buttons back.
                .onLongPressGesture(minimumDuration: 1) { if recordingMode { recordingMode = false } }
                .onTapGesture(perform: onTogglePause)

            // Darken the bottom so text stays readable on any photo.
            LinearGradient(colors: [.clear, .black.opacity(0.55), .black.opacity(0.92)],
                           startPoint: .init(x: 0.5, y: 0.35), endPoint: .bottom)
                .allowsHitTesting(false)

            if isPaused {
                Image(systemName: "play.fill")
                    .font(.system(size: 56))
                    .foregroundStyle(.white.opacity(0.8))
                    .frame(maxWidth: .infinity, maxHeight: .infinity)
                    .offset(y: -110) // above the caption
                    .allowsHitTesting(false)
            }

            // The sentence being read, in the reader's chosen caption style.
            if showCaptions {
                CaptionView(caption: caption, style: captionStyle)
                    .allowsHitTesting(false)
            }

            HStack(alignment: .bottom, spacing: 12) {
                VStack(alignment: .leading, spacing: 10) {
                    if let editionBadge {
                        Label(editionBadge, systemImage: "clock.arrow.circlepath")
                            .font(.caption.weight(.semibold))
                            .padding(.horizontal, 8)
                            .padding(.vertical, 3)
                            .background(.orange.opacity(0.85), in: Capsule())
                            .foregroundStyle(.black)
                    }
                    MetaRow(story: story, position: position, shown: shownPhoto)
                    Text(story.headline)
                        .font(.title3.weight(.bold))
                        .fixedSize(horizontal: false, vertical: true)
                    CoverageRow(story: story)
                }
                if !recordingMode {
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
            }
            .foregroundStyle(.white)
            .padding(.horizontal, 16)
            .padding(.bottom, recordingMode ? 40 : 108)   // clears the bottom bar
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
                Text("You've seen it all")
                    .font(.title.bold())
                Text("New editions arrive in the morning, at midday and in the evening.")
                    .multilineTextAlignment(.center)
                    .foregroundStyle(.white.opacity(0.75))
                    .padding(.horizontal, 32)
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

/// Shown at the bottom of the feed while the next earlier edition loads.
struct LoadingPage: View {
    var body: some View {
        ZStack {
            TopicStyle.gradient(nil)
            VStack(spacing: 14) {
                ProgressView()
                    .tint(.white)
                    .controlSize(.large)
                Text("Loading earlier news…")
                    .font(.headline)
                    .foregroundStyle(.white.opacity(0.85))
            }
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
            AILabel()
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
                       label: ReaderSettings.speedLabel(Double(rate)),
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
            Text(LocalizedStringKey(label))
                .font(.caption2.weight(.semibold))
        }
        .foregroundStyle(.white)
    }
}

/// Required disclosure (EU AI Act): the story text is written by AI.
struct AILabel: View {
    var body: some View {
        Label("AI summary", systemImage: "sparkles")
            .font(.caption2.weight(.bold))
            .foregroundStyle(.white)
            .padding(.horizontal, 7)
            .padding(.vertical, 3)
            .background(.white.opacity(0.2), in: Capsule())
            .overlay(Capsule().strokeBorder(.white.opacity(0.35), lineWidth: 0.5))
            .fixedSize()
            .accessibilityLabel("Summary written by AI")
    }
}
