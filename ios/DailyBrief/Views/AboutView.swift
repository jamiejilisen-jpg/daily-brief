import SwiftUI

struct AboutView: View {
    let edition: Edition?
    @Environment(\.dismiss) private var dismiss

    var body: some View {
        NavigationStack {
            List {
                Section("How Daily Brief works") {
                    Text(edition?.methodology ?? "No edition loaded yet.")
                }
                Section("Neutrality standards") {
                    Text("Only facts reported in the source articles are used.")
                    Text("Contested claims are attributed to whoever made them.")
                    Text("Competing views are stated in their supporters' own terms, with equal space.")
                    Text("Each story shows which outlets covered it and flags one-sided coverage.")
                }
                Section {
                    Text("Outlet labels (Left, Leans left, Center, Leans right, Right) are approximate ratings from public media-bias organizations. They describe an outlet's overall editorial lean, not any single article.")
                        .font(.footnote)
                } header: {
                    Text("About lean labels")
                }
                Section {
                    LabeledContent("Voice", value: Narrator.voiceDescription)
                    Text("For a more natural voice, download a Premium English voice on your iPhone: Settings → Accessibility → Spoken Content → Voices → English. Then restart Daily Brief.")
                        .font(.footnote)
                } header: {
                    Text("Narration")
                }
                if let edition {
                    Section("This edition") {
                        LabeledContent("Date", value: edition.date)
                        LabeledContent("Generated", value: Formatting.timestamp(edition.generatedAt))
                        LabeledContent("AI model", value: edition.model)
                    }
                }
            }
            .navigationTitle("About")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .confirmationAction) {
                    Button("Done") { dismiss() }
                }
            }
        }
    }
}
