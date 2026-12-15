import StoreKit
import SwiftUI

/// Reader settings: listening, captions, photos, topics, saved stories and app info.
struct SettingsView: View {
    let topics: [Topic]
    var edition: Edition? = nil
    @State private var showingAbout = false

    @Environment(SavedStore.self) private var saved
    @Environment(SubscriptionStore.self) private var subscriptions
    @Environment(\.dismiss) private var dismiss
    @AppStorage(ReaderSettings.welcomeDoneKey) private var welcomeDone = true

    @AppStorage(ReaderSettings.speedKey) private var speed = 1.0
    @AppStorage(ReaderSettings.autoAdvanceKey) private var autoAdvance = true
    @AppStorage(ReaderSettings.showCaptionsKey) private var showCaptions = true
    @AppStorage(CaptionStyle.storageKey) private var captionStyle: CaptionStyle = .standard
    @AppStorage(ReaderSettings.photoMotionKey) private var photoMotion = true
    @AppStorage(ReaderSettings.recordingModeKey) private var recordingMode = false
    @AppStorage(ReaderSettings.recordingUnlockedKey) private var recordingUnlocked = false
    @State private var versionTaps = 0
    @AppStorage(ReaderSettings.hiddenTopicsKey) private var hiddenTopicsStored = ""
    @AppStorage(ReaderSettings.newsLanguageKey) private var newsLanguage = "en"
    @AppStorage(ReaderSettings.newsRegionsKey) private var newsRegions = "intl"

    @State private var confirmingClear = false
    @State private var showingPaywall = false
    @State private var showingManage = false
    @State private var restoring = false

    var body: some View {
        NavigationStack {
            Form {
                if AppConfig.premiumEnabled {
                Section {
                    if subscriptions.isPremium {
                        Label("Premium is active", systemImage: "checkmark.seal.fill")
                            .foregroundStyle(.green)
                        Button("Manage subscription") { showingManage = true }
                    } else {
                        Button {
                            showingPaywall = true
                        } label: {
                            Label("Get Daily Brief Premium", systemImage: "sparkles")
                        }
                        Button(restoring ? "Restoring…" : "Restore purchases") {
                            restoring = true
                            Task {
                                await subscriptions.restore()
                                restoring = false
                            }
                        }
                        .disabled(restoring)
                    }
                } header: {
                    Text("Daily Brief Premium")
                } footer: {
                    if !subscriptions.isPremium {
                        Text("Earlier editions, unlimited saved stories and choosing your topics.")
                    }
                }
                }

                Section {
                    Picker("Language", selection: $newsLanguage) {
                        ForEach(ReaderSettings.languages, id: \.code) { language in
                            Text(language.name).tag(language.code)
                        }
                    }
                    ForEach(ReaderSettings.regions.filter { ReaderSettings.isAvailable(region: $0.id, language: newsLanguage) },
                            id: \.id) { region in
                        Toggle(regionLabel(region.id, region.name), isOn: regionBinding(region.id))
                            .disabled(isOnlyRegion(region.id))
                    }
                    Button("Show the welcome page again") {
                        welcomeDone = false
                        dismiss()
                    }
                } header: {
                    Text("News")
                } footer: {
                    Text("International news is available in English and Dutch. Dutch news is available in Dutch: choose Nederlands to add it.")
                }

                Section {
                    Picker("Reading speed", selection: $speed) {
                        ForEach(ReaderSettings.speeds, id: \.self) { value in
                            Text(value == 1 ? "Normal (1×)" : ReaderSettings.speedLabel(value)).tag(value)
                        }
                    }
                    Toggle("Play the next story automatically", isOn: $autoAdvance)
                } header: {
                    Text("Listening")
                } footer: {
                    Text("The speed button on each story also switches between 0.75×, 1×, 1.25× and 1.5×.")
                }

                Section("Captions") {
                    Toggle("Show captions", isOn: $showCaptions)
                    if showCaptions {
                        Picker("Caption style", selection: $captionStyle) {
                            ForEach(CaptionStyle.allCases) { style in
                                Text(style.title).tag(style)
                            }
                        }
                    }
                }

                Section {
                    Toggle("Slow zoom on photos", isOn: $photoMotion)
                } header: {
                    Text("Photos")
                } footer: {
                    Text("Turned off automatically when Reduce Motion is on in your iPhone's accessibility settings.")
                }

                if recordingUnlocked {
                Section {
                    Toggle("Clean screen for recording", isOn: $recordingMode)
                } header: {
                    Text("Recording")
                } footer: {
                    Text("Hides the tabs and buttons, so you can screen-record the feed for TikTok or Instagram. Press and hold the screen for a second to show them again.")
                }
                }

                if !topics.isEmpty {
                    Section {
                        ForEach(topics) { topic in
                            Toggle(settingsTitle(topic), isOn: topicBinding(topic.id))
                                .disabled(!subscriptions.isPremium || isLastVisible(topic.id))
                        }
                        if !subscriptions.isPremium {
                            Button("Choose topics with Premium") { showingPaywall = true }
                        }
                    } header: {
                        Text("Topics")
                    } footer: {
                        Text("Hidden topics are skipped in the feed. At least one topic stays on.")
                    }
                }

                Section("Saved stories") {
                    LabeledContent("Saved", value: "\(saved.items.count)")
                    Button("Remove all saved stories", role: .destructive) { confirmingClear = true }
                        .disabled(saved.items.isEmpty)
                }

                Section("About") {
                    Button { showingAbout = true } label: {
                        Label("About Daily Brief", systemImage: "info.circle")
                    }
                    LabeledContent("Version", value: Self.version)
                        .contentShape(Rectangle())
                        .onTapGesture {
                            // Hidden: 5 taps shows (or hides) the recording option, for making promo videos.
                            versionTaps += 1
                            if versionTaps >= 5 {
                                versionTaps = 0
                                recordingUnlocked.toggle()
                                if !recordingUnlocked { recordingMode = false }
                            }
                        }
                    Link("Privacy policy", destination: AppConfig.privacyURL)
                    Link("Terms of Use", destination: AppConfig.termsURL)
                    Text("Send feedback through the TestFlight app: open Daily Brief there and tap Send Beta Feedback.")
                        .font(.footnote)
                        .foregroundStyle(.secondary)
                }
            }
            .sheet(isPresented: $showingAbout) { AboutView(edition: edition) }
            .navigationTitle("Settings")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .confirmationAction) {
                    Button("Done") { dismiss() }
                }
            }
            .sheet(isPresented: $showingPaywall) {
                PaywallView()
                    .environment(subscriptions)
            }
            .manageSubscriptionsSheet(isPresented: $showingManage)
            .confirmationDialog("Remove all \(saved.items.count) saved stories?",
                                isPresented: $confirmingClear, titleVisibility: .visible) {
                Button("Remove all", role: .destructive) { saved.removeAll() }
            }
        }
    }

    private var hiddenTopics: Set<String> { ReaderSettings.hiddenTopics(hiddenTopicsStored) }

    /// Two topics can both be called "Sport": the Dutch one gets a flag.
    private func settingsTitle(_ topic: Topic) -> String {
        let shared = topics.filter { $0.title == topic.title }.count > 1
        return shared && topic.id.hasPrefix("nl-") ? "🇳🇱 \(topic.title)" : topic.title
    }

    private var enabledRegions: Set<String> { Set(newsRegions.split(separator: ",").map(String.init)) }

    private func regionLabel(_ id: String, _ name: String) -> String {
        let localized = NSLocalizedString(name, comment: "news region")
        return id == "nl" ? "🇳🇱 \(localized)" : "🌍 \(localized)"
    }

    private func regionBinding(_ id: String) -> Binding<Bool> {
        Binding(
            get: { enabledRegions.contains(id) },
            set: { on in
                var regions = enabledRegions
                if on { regions.insert(id) } else { regions.remove(id) }
                newsRegions = ReaderSettings.regions.map(\.id).filter(regions.contains).joined(separator: ",")
            }
        )
    }

    /// At least one region stays on.
    private func isOnlyRegion(_ id: String) -> Bool {
        ReaderSettings.orderedRegions(newsRegions, language: newsLanguage) == [id]
    }

    private func topicBinding(_ id: String) -> Binding<Bool> {
        Binding(
            get: { !hiddenTopics.contains(id) },
            set: { visible in
                var hidden = hiddenTopics
                if visible { hidden.remove(id) } else { hidden.insert(id) }
                hiddenTopicsStored = ReaderSettings.storeHiddenTopics(hidden)
            }
        )
    }

    private func isLastVisible(_ id: String) -> Bool {
        !hiddenTopics.contains(id) && topics.filter { !hiddenTopics.contains($0.id) }.count == 1
    }

    private static var version: String {
        let info = Bundle.main.infoDictionary
        let short = info?["CFBundleShortVersionString"] as? String ?? "?"
        let build = info?["CFBundleVersion"] as? String ?? "?"
        return "\(short) (\(build))"
    }
}
