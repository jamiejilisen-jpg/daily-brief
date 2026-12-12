import SwiftUI

/// First launch: choose English or Dutch, and (in Dutch) which news to follow.
/// The text is shown in the language being chosen, whatever the iPhone's language.
struct WelcomeView: View {
    /// Called with the chosen news language ("en"/"nl") and regions ("intl", "nl,intl", ...).
    let onDone: (_ language: String, _ regions: String) -> Void

    @State private var language: String?
    @State private var dutchNews = true
    @State private var worldNews = true

    var body: some View {
        ZStack {
            LinearGradient(colors: [Color(red: 0.05, green: 0.16, blue: 0.30), Color(red: 0.02, green: 0.05, blue: 0.10)],
                           startPoint: .top, endPoint: .bottom)
                .ignoresSafeArea()

            VStack(spacing: 28) {
                Spacer()
                Image(systemName: "play.circle.fill")
                    .font(.system(size: 72))
                    .foregroundStyle(.white, Color(red: 0.16, green: 0.60, blue: 0.62))
                Text(verbatim: "Daily Brief")
                    .font(.largeTitle.bold())

                if language == "nl" {
                    dutchChoices
                } else {
                    languageChoices
                }
                Spacer()
            }
            .padding(.horizontal, 28)
            .foregroundStyle(.white)
            .animation(.easeInOut(duration: 0.25), value: language)
        }
    }

    private var languageChoices: some View {
        VStack(spacing: 14) {
            Text(verbatim: "Choose your language · Kies je taal")
                .font(.headline)
                .foregroundStyle(.white.opacity(0.8))
                .multilineTextAlignment(.center)
            choiceButton(flag: "🇬🇧", title: "English", subtitle: "International news") {
                onDone("en", "intl")
            }
            choiceButton(flag: "🇳🇱", title: "Nederlands", subtitle: "Nederlands en internationaal nieuws") {
                language = "nl"
            }
            Text(verbatim: "You can change this later in Settings. · Je kunt dit later wijzigen in Instellingen.")
                .font(.footnote)
                .foregroundStyle(.white.opacity(0.6))
                .multilineTextAlignment(.center)
                .padding(.top, 6)
        }
    }

    private var dutchChoices: some View {
        VStack(spacing: 16) {
            Text(verbatim: "Welk nieuws wil je volgen?")
                .font(.headline)
            VStack(spacing: 0) {
                Toggle(isOn: $dutchNews) { Text(verbatim: "🇳🇱  Nederlands nieuws") }
                    .padding()
                Divider().overlay(.white.opacity(0.2))
                Toggle(isOn: $worldNews) { Text(verbatim: "🌍  Internationaal nieuws") }
                    .padding()
            }
            .tint(Color(red: 0.16, green: 0.60, blue: 0.62))
            .background(.white.opacity(0.1), in: RoundedRectangle(cornerRadius: 14))

            Button {
                let regions = [dutchNews ? "nl" : nil, worldNews ? "intl" : nil].compactMap { $0 }
                onDone("nl", regions.joined(separator: ","))
            } label: {
                Text(verbatim: "Beginnen")
                    .font(.headline)
                    .frame(maxWidth: .infinity)
                    .padding()
                    .background(.white, in: RoundedRectangle(cornerRadius: 14))
                    .foregroundStyle(.black)
            }
            .disabled(!dutchNews && !worldNews)
            .opacity(!dutchNews && !worldNews ? 0.4 : 1)

            Button { language = nil } label: {
                Text(verbatim: "← Terug · Back")
                    .font(.subheadline)
                    .foregroundStyle(.white.opacity(0.7))
            }
        }
    }

    private func choiceButton(flag: String, title: String, subtitle: String, action: @escaping () -> Void) -> some View {
        Button(action: action) {
            HStack(spacing: 14) {
                Text(verbatim: flag).font(.system(size: 36))
                VStack(alignment: .leading, spacing: 2) {
                    Text(verbatim: title).font(.title3.bold())
                    Text(verbatim: subtitle).font(.subheadline).foregroundStyle(.white.opacity(0.7))
                }
                Spacer()
                Image(systemName: "chevron.right").foregroundStyle(.white.opacity(0.6))
            }
            .padding()
            .frame(maxWidth: .infinity)
            .background(.white.opacity(0.1), in: RoundedRectangle(cornerRadius: 14))
        }
        .buttonStyle(.plain)
    }
}
