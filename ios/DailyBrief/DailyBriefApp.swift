import SwiftUI

@main
struct DailyBriefApp: App {
    @State private var store = EditionStore()
    @State private var saved = SavedStore()

    var body: some Scene {
        WindowGroup {
            FeedView()
                .environment(store)
                .environment(saved)
        }
    }
}
