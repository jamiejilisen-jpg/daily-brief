import SwiftUI

/// Full-screen vertical feed: swipe between stories, each one read aloud with live captions.
/// When a story finishes, the feed moves on to the next one by itself.
struct FeedView: View {
    @Environment(EditionStore.self) private var store
    @Environment(SavedStore.self) private var saved
    @Environment(\.scenePhase) private var scenePhase
    @State private var narrator = Narrator()
    @State private var currentID: String?
    @State private var detailStory: Story?
    @State private var showingList = false
    @State private var showingAbout = false
    @State private var showingSaved = false

    private var items: [FeedItem] {
        store.edition.map(FeedItem.feed(for:)) ?? []
    }

    private var currentItem: FeedItem? {
        items.first { $0.id == currentID }
    }

    var body: some View {
        ZStack(alignment: .top) {
            Color.black.ignoresSafeArea()

            if items.isEmpty {
                ContentUnavailableView("No edition yet", systemImage: "newspaper",
                                       description: Text(store.errorMessage ?? "Today's brief hasn't been downloaded."))
                    .foregroundStyle(.white)
            } else {
                ScrollView(.vertical) {
                    LazyVStack(spacing: 0) {
                        ForEach(items) { item in
                            page(for: item)
                                .containerRelativeFrame([.horizontal, .vertical])
                                .id(item.id)
                        }
                    }
                    .scrollTargetLayout()
                }
                .scrollTargetBehavior(.paging)
                .scrollPosition(id: $currentID)
                .scrollIndicators(.hidden)
                .ignoresSafeArea()

                TopBar(
                    topics: store.edition?.topics ?? [],
                    currentTopicID: currentItem?.topicID,
                    isSample: store.edition?.isSample ?? false,
                    updatedAt: store.edition?.generatedDate,
                    savedCount: saved.items.count,
                    onSelectTopic: { topicID in jump(to: "intro-\(topicID)") },
                    onShowSaved: { showingSaved = true },
                    onShowList: { showingList = true },
                    onShowAbout: { showingAbout = true }
                )
            }
        }
        .preferredColorScheme(.dark)
        .onAppear {
            narrator.onFinish = { finishedID in advance(after: finishedID) }
            UIApplication.shared.isIdleTimerDisabled = true
            if currentID == nil { currentID = items.first?.id }
        }
        .onDisappear {
            narrator.stop()
            UIApplication.shared.isIdleTimerDisabled = false
        }
        .onChange(of: currentID) { _, _ in
            playCurrent()
            prefetchUpcomingPhotos()
        }
        .onChange(of: store.edition?.generatedAt) { _, _ in
            // A new edition arrived: start again from the top.
            narrator.stop()
            currentID = items.first?.id
            playCurrent()
        }
        .onChange(of: scenePhase) { _, phase in
            switch phase {
            case .active: Task { await store.refresh() }
            case .background: narrator.pause()
            default: break
            }
        }
        .onChange(of: detailStory) { _, story in
            if story == nil { narrator.resume() } else { narrator.pause() }
        }
        .task { await store.refresh() }
        .sheet(item: $detailStory) { story in
            NavigationStack {
                StoryDetailView(story: story)
                    .toolbar {
                        ToolbarItem(placement: .topBarLeading) {
                            let alreadySaved = isSaved(story)
                            Button {
                                toggleSave(story)
                            } label: {
                                Label(alreadySaved ? "Saved" : "Save",
                                      systemImage: alreadySaved ? "bookmark.fill" : "bookmark")
                            }
                        }
                        ToolbarItem(placement: .confirmationAction) {
                            Button("Done") { detailStory = nil }
                        }
                    }
            }
        }
        .sheet(isPresented: $showingSaved, onDismiss: { narrator.resume() }) {
            SavedView()
                .environment(saved)
                .onAppear { narrator.pause() }
        }
        .sheet(isPresented: $showingList, onDismiss: { narrator.resume() }) {
            EditionView()
                .environment(store)
                .onAppear { narrator.pause() }
        }
        .sheet(isPresented: $showingAbout, onDismiss: { narrator.resume() }) {
            AboutView(edition: store.edition)
                .onAppear { narrator.pause() }
        }
    }

    @ViewBuilder
    private func page(for item: FeedItem) -> some View {
        let isCurrent = narrator.currentID == item.id
        let caption = CaptionLine.current(in: item.spokenText, spokenRange: isCurrent ? narrator.spokenRange : nil)

        switch item {
        case .intro(let topic):
            IntroPage(topic: topic, date: store.edition?.date ?? "",
                      editionLabel: store.edition?.editionLabel, caption: caption)
                .contentShape(Rectangle())
                .onTapGesture { narrator.togglePause() }
        case .story(let story, let topicID, let index, let count):
            StoryPage(
                story: story,
                topicID: topicID,
                position: "\(index) of \(count)",
                caption: caption,
                isActive: currentID == item.id,
                isPaused: isCurrent && narrator.isPaused,
                isSaved: isSaved(story),
                rate: narrator.rate,
                onTogglePause: { narrator.togglePause() },
                onCycleRate: { narrator.cycleRate() },
                onToggleSave: { toggleSave(story) },
                onShowDetails: { detailStory = story }
            )
        case .end:
            EndPage(onRestart: { jump(to: items.first?.id) })
        }
    }

    private func playCurrent() {
        guard let item = currentItem else { return }
        guard narrator.currentID != item.id else { return }
        narrator.play(item.spokenText, id: item.id, audio: item.audio)
    }

    private func advance(after finishedID: String) {
        guard finishedID == currentID,
              let index = items.firstIndex(where: { $0.id == finishedID }),
              index + 1 < items.count,
              detailStory == nil, !showingList, !showingAbout, !showingSaved
        else { return }
        jump(to: items[index + 1].id)
    }

    private func isSaved(_ story: Story) -> Bool {
        saved.isSaved(story, editionKey: store.edition?.key ?? "")
    }

    private func toggleSave(_ story: Story) {
        guard let edition = store.edition else { return }
        let topic = edition.topics.first { $0.stories.contains(story) }
        saved.toggle(story, topicTitle: topic?.title ?? "", date: edition.date, editionKey: edition.key)
    }

    /// Fetch the next few pages' photos now, so they are ready when you swipe.
    private func prefetchUpcomingPhotos() {
        guard let index = items.firstIndex(where: { $0.id == currentID }) else { return }
        let upcoming = items.dropFirst(index + 1).prefix(3)
        var urls: [URL] = []
        for item in upcoming {
            switch item {
            case .story(let story, _, _, _): urls += story.photos.compactMap { URL(string: $0.url) }
            case .intro(let topic): urls += [topic.image].compactMap { $0 }.compactMap { URL(string: $0.url) }
            case .end: break
            }
        }
        ImageLoader.shared.prefetch(urls)
    }

    private func jump(to id: String?) {
        guard let id else { return }
        withAnimation(.easeInOut(duration: 0.45)) { currentID = id }
    }
}

/// Topic tabs across the top, TikTok-style.
private struct TopBar: View {
    let topics: [Topic]
    let currentTopicID: String?
    let isSample: Bool
    let updatedAt: Date?
    let savedCount: Int
    let onSelectTopic: (String) -> Void
    let onShowSaved: () -> Void
    let onShowList: () -> Void
    let onShowAbout: () -> Void

    var body: some View {
        VStack(spacing: 6) {
            HStack(spacing: 0) {
                Button(action: onShowSaved) {
                    Image(systemName: savedCount > 0 ? "bookmark.fill" : "bookmark")
                        .frame(width: 44, height: 44)
                }
                .accessibilityLabel("Saved stories, \(savedCount)")

                Spacer(minLength: 4)

                HStack(spacing: 18) {
                    ForEach(topics) { topic in
                        let selected = topic.id == currentTopicID
                        Button { onSelectTopic(topic.id) } label: {
                            VStack(spacing: 4) {
                                Text(topic.shortTitle)
                                    .font(.subheadline.weight(selected ? .bold : .medium))
                                    .foregroundStyle(selected ? .white : .white.opacity(0.65))
                                Capsule()
                                    .fill(selected ? Color.white : Color.clear)
                                    .frame(width: 22, height: 3)
                            }
                        }
                    }
                }

                Spacer(minLength: 4)

                Menu {
                    Button(action: onShowList) { Label("Show as list", systemImage: "list.bullet") }
                    Button(action: onShowSaved) { Label("Saved stories", systemImage: "bookmark") }
                    Button(action: onShowAbout) { Label("About Daily Brief", systemImage: "info.circle") }
                } label: {
                    Image(systemName: "ellipsis.circle")
                        .frame(width: 44, height: 44)
                }
                .accessibilityLabel("More")
            }
            .font(.title3)
            .foregroundStyle(.white)
            .padding(.horizontal, 8)

            if isSample {
                Text("Sample content")
                    .font(.caption2.weight(.semibold))
                    .padding(.horizontal, 8)
                    .padding(.vertical, 3)
                    .background(.orange.opacity(0.85), in: Capsule())
                    .foregroundStyle(.black)
            } else if let updatedAt {
                UpdatedLabel(updatedAt: updatedAt)
            }
        }
        .shadow(color: .black.opacity(0.5), radius: 6)
    }
}

/// "Updated 2 hours ago", shown for a few seconds when the app opens or a new edition
/// arrives, then faded out. Orange when an edition seems to have been missed.
private struct UpdatedLabel: View {
    let updatedAt: Date

    @Environment(\.scenePhase) private var scenePhase
    @State private var visible = false
    @State private var shownAt = Date()

    /// Editions come every 6 hours; older than this means one did not arrive.
    static let staleAfter: TimeInterval = 9 * 3600
    static let showFor: Duration = .seconds(3)

    var body: some View {
        let stale = shownAt.timeIntervalSince(updatedAt) > Self.staleAfter
        let relative = updatedAt.formatted(.relative(presentation: .named, unitsStyle: .wide))
        Label("Updated \(relative)", systemImage: stale ? "exclamationmark.circle" : "clock")
            .font(.caption2.weight(.medium))
            .foregroundStyle(stale ? Color.orange : Color.white.opacity(0.7))
            .accessibilityLabel(stale ? "News may be out of date. Updated \(relative)" : "Updated \(relative)")
            .opacity(visible ? 1 : 0)
            .task(id: updatedAt) { await flash() }
            .onChange(of: scenePhase) { _, phase in
                if phase == .active { Task { await flash() } }
            }
    }

    private func flash() async {
        shownAt = Date()
        withAnimation(.easeIn(duration: 0.2)) { visible = true }
        try? await Task.sleep(for: Self.showFor)
        withAnimation(.easeOut(duration: 0.6)) { visible = false }
    }
}
