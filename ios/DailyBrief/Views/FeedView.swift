import SwiftUI

/// Full-screen vertical feed: swipe between stories, each one read aloud with live captions.
/// When a story finishes, the feed moves on to the next one by itself.
struct FeedView: View {
    @Environment(EditionStore.self) private var store
    @Environment(\.scenePhase) private var scenePhase
    @State private var narrator = Narrator()
    @State private var currentID: String?
    @State private var detailStory: Story?
    @State private var showingList = false
    @State private var showingAbout = false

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
                    onSelectTopic: { topicID in jump(to: "intro-\(topicID)") },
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
        .onChange(of: currentID) { _, _ in playCurrent() }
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
                        ToolbarItem(placement: .confirmationAction) {
                            Button("Done") { detailStory = nil }
                        }
                    }
            }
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
            IntroPage(topic: topic, date: store.edition?.date ?? "", caption: caption)
                .contentShape(Rectangle())
                .onTapGesture { narrator.togglePause() }
        case .story(let story, let topicID, let index, let count):
            StoryPage(
                story: story,
                topicID: topicID,
                position: "\(index) of \(count)",
                caption: caption,
                isPaused: isCurrent && narrator.isPaused,
                rate: narrator.rate,
                onTogglePause: { narrator.togglePause() },
                onCycleRate: { narrator.cycleRate() },
                onShowDetails: { detailStory = story }
            )
        case .end:
            EndPage(onRestart: { jump(to: items.first?.id) })
        }
    }

    private func playCurrent() {
        guard let item = currentItem else { return }
        guard narrator.currentID != item.id else { return }
        narrator.play(item.spokenText, id: item.id, audioURL: item.audio?.resolvedURL)
    }

    private func advance(after finishedID: String) {
        guard finishedID == currentID,
              let index = items.firstIndex(where: { $0.id == finishedID }),
              index + 1 < items.count,
              detailStory == nil, !showingList, !showingAbout
        else { return }
        jump(to: items[index + 1].id)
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
    let onSelectTopic: (String) -> Void
    let onShowList: () -> Void
    let onShowAbout: () -> Void

    var body: some View {
        VStack(spacing: 6) {
            HStack(spacing: 0) {
                Button(action: onShowList) {
                    Image(systemName: "list.bullet")
                        .frame(width: 44, height: 44)
                }
                .accessibilityLabel("Show as list")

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

                Button(action: onShowAbout) {
                    Image(systemName: "info.circle")
                        .frame(width: 44, height: 44)
                }
                .accessibilityLabel("About Daily Brief")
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
            }
        }
        .shadow(color: .black.opacity(0.5), radius: 6)
    }
}
