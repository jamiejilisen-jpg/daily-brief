import SwiftUI

/// Full-screen vertical feed: swipe between stories, each one read aloud with live captions.
/// When a story finishes, the feed moves on to the next one by itself. After the latest
/// edition come the earlier ones, loaded as you reach them.
struct FeedView: View {
    @Environment(EditionStore.self) private var store
    @Environment(SavedStore.self) private var saved
    @Environment(SubscriptionStore.self) private var subscriptions
    @Environment(\.scenePhase) private var scenePhase
    @State private var narrator = Narrator()
    @State private var currentID: String?
    @State private var detail: StoryContext?
    @State private var showingList = false
    @State private var showingAbout = false
    @State private var showingSaved = false
    @State private var showingSettings = false
    @State private var showingPaywall = false
    @AppStorage(ReaderSettings.recordingModeKey) private var recordingMode = false

    @AppStorage(ReaderSettings.speedKey) private var speed = 1.0
    @AppStorage(ReaderSettings.autoAdvanceKey) private var autoAdvance = true
    @AppStorage(ReaderSettings.hiddenTopicsKey) private var hiddenTopicsStored = ""
    @AppStorage(ReaderSettings.newsLanguageKey) private var newsLanguage = "en"
    @AppStorage(ReaderSettings.newsRegionsKey) private var newsRegions = "intl"
    @AppStorage(ReaderSettings.welcomeDoneKey) private var welcomeDone = false

    /// Choosing topics is a Premium feature; without it every topic shows.
    private var hiddenTopics: Set<String> {
        subscriptions.isPremium ? ReaderSettings.hiddenTopics(hiddenTopicsStored) : []
    }

    private var items: [FeedItem] {
        let premium = subscriptions.isPremium
        let latestCount = store.latestEditions.count
        // Without Premium: the latest edition of every region you follow.
        let editions = premium ? store.editions : Array(store.editions.prefix(latestCount * AppConfig.freeEditions))
        let moreExist = store.canLoadOlder || store.editions.count > editions.count
        return FeedItem.feed(for: editions, latestCount: latestCount, canLoadMore: premium && store.canLoadOlder,
                             hiddenTopics: hiddenTopics, locked: !premium && moreExist)
    }

    /// Topic tabs: the topics of every region you follow, in feed order.
    private var allTopics: [Topic] { store.latestEditions.flatMap(\.topics) }

    private var currentItem: FeedItem? {
        items.first { $0.id == currentID }
    }

    var body: some View {
        ZStack(alignment: .top) {
            Color.black.ignoresSafeArea()

            if store.edition == nil {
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

                if !recordingMode {
                TopBar(
                    topics: Self.oneTabPerTitle(allTopics.filter { !hiddenTopics.contains($0.id) }),
                    currentTopicID: currentTab,
                    isSample: store.edition?.isSample ?? false,
                    updatedAt: store.edition?.generatedDate,
                    onSelectTopic: { topicID in jumpToTopic(topicID) }
                )

                VStack {
                    Spacer()
                    BottomBar(
                        savedCount: saved.items.count,
                        onShowList: { showingList = true },
                        onShowSaved: { showingSaved = true },
                        onShowSettings: { showingSettings = true }
                    )
                }
                }
            }

            // First launch: choose English or Dutch. Drawn on top of everything, so it
            // shows even before an edition has downloaded.
            if !welcomeDone {
                WelcomeView { language, regions in
                    newsLanguage = language
                    newsRegions = regions
                    withAnimation(.easeOut(duration: 0.3)) { welcomeDone = true }
                    applyNewsChoice()
                    currentID = items.first?.id
                    playCurrent()
                }
                .transition(.opacity)
                .zIndex(10)
            }
        }
        .preferredColorScheme(.dark)
        .onAppear {
            narrator.onFinish = { finishedID in advance(after: finishedID) }
            UIApplication.shared.isIdleTimerDisabled = true
            if currentID == nil { currentID = items.first?.id }
            openScreenForScreenshots()
        }
        .onDisappear {
            narrator.stop()
            UIApplication.shared.isIdleTimerDisabled = false
        }
        .onChange(of: currentID) { _, _ in
            playCurrent()
            prefetchUpcomingPhotos()
        }
        .onChange(of: scenePhase) { _, phase in
            switch phase {
            case .active: Task { await store.refresh() }
            case .background: narrator.pause()
            default: break
            }
        }
        .onChange(of: speed) { _, newSpeed in narrator.setRate(Float(newSpeed)) }
        .onChange(of: newsLanguage) { _, _ in applyNewsChoice() }
        .onChange(of: newsRegions) { _, _ in applyNewsChoice() }
        .onChange(of: store.latestEditions.map(\.key)) { _, _ in
            // New editions arrived or the regions changed: start again from the top.
            if currentItem == nil || currentItem?.context?.isLatest == true {
                narrator.stop()
                currentID = items.first?.id
                playCurrent()
            }
        }
        .onChange(of: hiddenTopicsStored) { _, _ in
            // The story being read may have been hidden: continue with the first visible one.
            if currentItem == nil { currentID = items.first?.id }
        }
        .onChange(of: detail) { _, context in
            if context == nil { narrator.resume() } else { narrator.pause() }
        }
        .task { await store.refresh() }
        .sheet(item: $detail) { context in
            NavigationStack {
                StoryDetailView(story: context.story, topicTitle: context.topicTitle)
                    .toolbar {
                        ToolbarItem(placement: .topBarLeading) {
                            let alreadySaved = isSaved(context)
                            Button {
                                toggleSave(context)
                            } label: {
                                Label(alreadySaved ? "Saved" : "Save",
                                      systemImage: alreadySaved ? "bookmark.fill" : "bookmark")
                            }
                        }
                        ToolbarItem(placement: .confirmationAction) {
                            Button("Done") { detail = nil }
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
                .environment(saved)
                .onAppear { narrator.pause() }
        }
        .sheet(isPresented: $showingSettings, onDismiss: { narrator.resume() }) {
            SettingsView(topics: allTopics, edition: store.edition)
                .environment(saved)
                .environment(subscriptions)
                .onAppear { narrator.pause() }
        }
        .sheet(isPresented: $showingPaywall, onDismiss: { narrator.resume() }) {
            PaywallView()
                .environment(subscriptions)
                .onAppear { narrator.pause() }
        }
        .sheet(isPresented: $showingAbout, onDismiss: { narrator.resume() }) {
            AboutView(edition: store.edition)
                .onAppear { narrator.pause() }
        }
    }

    @ViewBuilder
    private func page(for item: FeedItem) -> some View {
        switch item {
        case .story(let context):
            let isCurrent = narrator.currentID == item.id
            StoryPage(
                story: context.story,
                topicID: context.topicID,
                position: String(format: NSLocalizedString("%lld of %lld", comment: "story position"),
                                 context.index, context.count),
                editionBadge: context.editionBadge,
                caption: CaptionLine.current(in: item.spokenText,
                                             spokenRange: isCurrent ? narrator.spokenRange : nil),
                isActive: currentID == item.id,
                isPaused: isCurrent && narrator.isPaused,
                isSaved: isSaved(context),
                rate: narrator.rate,
                onTogglePause: { narrator.togglePause() },
                onCycleRate: { narrator.cycleRate() },
                onToggleSave: { toggleSave(context) },
                onShowDetails: { detail = context }
            )
        case .loadMore:
            LoadingPage()
                .task { await loadOlder() }
        case .end:
            EndPage(onRestart: { jump(to: items.first?.id) })
        case .premiumTeaser:
            PremiumTeaserPage(onUnlock: { showingPaywall = true })
        }
    }

    private func playCurrent() {
        guard welcomeDone else { return }  // quiet until a language is chosen
        guard let item = currentItem, item.context != nil else {
            narrator.stop()
            return
        }
        guard narrator.currentID != item.id else { return }
        narrator.play(item.spokenText, id: item.id, audio: item.audio, language: item.context?.language ?? "en")
    }

    private func advance(after finishedID: String) {
        guard finishedID == currentID,
              let index = items.firstIndex(where: { $0.id == finishedID }),
              index + 1 < items.count,
              autoAdvance,
              detail == nil, !showingList, !showingAbout, !showingSaved, !showingSettings, !showingPaywall
        else { return }
        jump(to: items[index + 1].id)
    }

    /// Loads the next earlier edition; if the reader is waiting on the loading page,
    /// moves on to its first story.
    private func loadOlder() async {
        let position = items.firstIndex { $0.id == FeedItem.loadMoreID }
        await store.loadOlder()
        if currentID == FeedItem.loadMoreID, let position, position < items.count,
           items[position].id != FeedItem.loadMoreID {
            currentID = items[position].id
        }
    }

    /// Topics that share a tab name (international and Dutch sport) get a single tab.
    static func oneTabPerTitle(_ topics: [Topic]) -> [Topic] {
        var seen = Set<String>()
        return topics.filter { seen.insert($0.tabTitle).inserted }
    }

    /// The tab of the story on screen: the first topic with the same tab name.
    private var currentTab: String? {
        guard let id = currentItem?.topicID else { return nil }
        let title = allTopics.first { $0.id == id }?.tabTitle
        return allTopics.first { $0.tabTitle == title }?.id ?? id
    }

    /// Topic tabs jump to that topic's first story in the edition you are reading.
    private func jumpToTopic(_ topicID: String) {
        let title = allTopics.first { $0.id == topicID }?.tabTitle
        let ids = Set(allTopics.filter { $0.tabTitle == title }.map(\.id)).union([topicID])
        let editionKey = currentItem?.context?.editionKey ?? store.edition?.key
        let target = items.first { $0.context?.editionKey == editionKey && ids.contains($0.topicID ?? "") }
            ?? items.first { ids.contains($0.topicID ?? "") }
        jump(to: target?.id)
    }

    /// Language or regions changed in Settings: load the matching news.
    private func applyNewsChoice() {
        store.configure(language: newsLanguage, regions: newsRegions)
    }

    private func isSaved(_ context: StoryContext) -> Bool {
        saved.isSaved(context.story, editionKey: context.editionKey)
    }

    private func toggleSave(_ context: StoryContext) {
        // Without Premium, saving is limited; removing a saved story is always allowed.
        if !subscriptions.isPremium, !isSaved(context), saved.items.count >= AppConfig.freeSavedLimit {
            showingPaywall = true
            return
        }
        saved.toggle(context.story, topicTitle: context.topicTitle,
                     date: context.editionDate, editionKey: context.editionKey)
    }

    /// Fetch the next few pages' photos now, so they are ready when you swipe.
    private func prefetchUpcomingPhotos() {
        guard let index = items.firstIndex(where: { $0.id == currentID }) else { return }
        let urls = items.dropFirst(index + 1).prefix(3)
            .compactMap(\.context)
            .flatMap { $0.story.photos.compactMap(\.resolvedURL) }
        ImageLoader.shared.prefetch(urls)
    }

    /// For App Store screenshots (tools/screenshots.sh): launch with
    /// `-screenshot feed|world|tech|details|settings|paywall`.
    private func openScreenForScreenshots() {
        #if DEBUG
        let args = ProcessInfo.processInfo.arguments
        if args.contains("-screenshot") { welcomeDone = true }
        guard let index = args.firstIndex(of: "-screenshot"), index + 1 < args.count else { return }
        let mode = args[index + 1]
        DispatchQueue.main.asyncAfter(deadline: .now() + 2) {
            switch mode {
            case "world", "tech": jumpToTopic(mode)
            case "details": detail = currentItem?.context
            case "settings": showingSettings = true
            case "paywall": showingPaywall = true
            default: break
            }
        }
        #endif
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
    let onSelectTopic: (String) -> Void

    var body: some View {
        VStack(spacing: 6) {
            HStack(spacing: 0) {
                // Scrolls sideways when you follow more topics than fit.
                ScrollViewReader { proxy in
                    ScrollView(.horizontal) {
                        HStack(spacing: 18) {
                            ForEach(topics) { topic in
                                let selected = topic.id == currentTopicID
                                Button { onSelectTopic(topic.id) } label: {
                                    VStack(spacing: 4) {
                                        Text(topic.tabTitle)
                                            .font(.subheadline.weight(selected ? .bold : .medium))
                                            .foregroundStyle(selected ? .white : .white.opacity(0.65))
                                            .fixedSize()
                                        Capsule()
                                            .fill(selected ? Color.white : Color.clear)
                                            .frame(width: 22, height: 3)
                                    }
                                }
                                .id(topic.id)
                            }
                        }
                        .padding(.horizontal, 6)
                    }
                    .scrollIndicators(.hidden)
                    .onChange(of: currentTopicID) { _, id in
                        guard let id else { return }
                        withAnimation(.easeInOut(duration: 0.3)) { proxy.scrollTo(id, anchor: .center) }
                    }
                }

            }
            .frame(height: 44)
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

/// Floating glass pill at the bottom: the full list, saved stories and settings.
private struct BottomBar: View {
    let savedCount: Int
    let onShowList: () -> Void
    let onShowSaved: () -> Void
    let onShowSettings: () -> Void

    var body: some View {
        HStack(spacing: 0) {
            item("List", icon: "list.bullet", action: onShowList)
            item("Saved", icon: savedCount > 0 ? "bookmark.fill" : "bookmark", action: onShowSaved)
                .overlay(alignment: .topTrailing) {
                    if savedCount > 0 {
                        Text("\(savedCount)")
                            .font(.caption2.weight(.bold))
                            .foregroundStyle(.black)
                            .padding(.horizontal, 5)
                            .frame(minWidth: 17, minHeight: 17)
                            .background(Color(red: 1, green: 0.84, blue: 0.04), in: Capsule())
                            .offset(x: -18, y: 2)
                            .accessibilityHidden(true)
                    }
                }
            item("Settings", icon: "gearshape.fill", action: onShowSettings)
        }
        .padding(.horizontal, 10)
        .padding(.vertical, 8)
        .frame(maxWidth: 300)
        .background(.ultraThinMaterial.opacity(0.9), in: Capsule())
        .overlay(Capsule().strokeBorder(.white.opacity(0.25), lineWidth: 0.5))
        .environment(\.colorScheme, .dark)
        .shadow(color: .black.opacity(0.35), radius: 12, y: 4)
        .padding(.bottom, 6)
    }

    private func item(_ title: LocalizedStringKey, icon: String, action: @escaping () -> Void) -> some View {
        Button(action: action) {
            VStack(spacing: 3) {
                Image(systemName: icon)
                    .font(.system(size: 19, weight: .semibold))
                    .frame(height: 24)
                Text(title)
                    .font(.caption2.weight(.semibold))
            }
            .foregroundStyle(.white)
            .frame(maxWidth: .infinity, minHeight: 48)
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
    }
}
