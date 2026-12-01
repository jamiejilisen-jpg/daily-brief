import SwiftUI

@main
struct DailyBriefApp: App {
    @State private var store = EditionStore()

    var body: some Scene {
        WindowGroup {
            EditionView()
                .environment(store)
        }
    }
}
