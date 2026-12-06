import SwiftUI

@main
struct DailyBriefApp: App {
    @State private var store = EditionStore()
    @State private var saved = SavedStore()
    @State private var subscriptions = SubscriptionStore()

    var body: some Scene {
        WindowGroup {
            FeedView()
                .environment(store)
                .environment(saved)
                .environment(subscriptions)
        }
    }
}
