import StoreKit
import SwiftUI

/// Apple's subscription screen (prices, trial, renewal terms, purchase and restore are all
/// handled by Apple), with our own explanation of what Premium adds.
struct PaywallView: View {
    @Environment(SubscriptionStore.self) private var subscriptions
    @Environment(\.dismiss) private var dismiss

    var body: some View {
        SubscriptionStoreView(productIDs: AppConfig.premiumProductIDs) {
            VStack(spacing: 16) {
                Image(systemName: "sparkles")
                    .font(.system(size: 44, weight: .semibold))
                    .foregroundStyle(TopicStyle.accent("world"))
                Text("Daily Brief Premium")
                    .font(.largeTitle.weight(.heavy))
                    .multilineTextAlignment(.center)
                VStack(alignment: .leading, spacing: 12) {
                    Feature(symbol: "clock.arrow.circlepath", text: "Scroll back through earlier editions")
                    Feature(symbol: "bookmark.fill", text: "Save as many stories as you like")
                    Feature(symbol: "slider.horizontal.3", text: "Choose the topics you follow")
                }
            }
            .foregroundStyle(.white)
            .padding(.horizontal, 24)
            .padding(.top, 32)
        }
        .subscriptionStorePolicyDestination(url: AppConfig.privacyURL, for: .privacyPolicy)
        .subscriptionStorePolicyDestination(url: AppConfig.termsURL, for: .termsOfService)
        .storeButton(.visible, for: .restorePurchases)
        .storeButton(.visible, for: .cancellation)
        .background(TopicStyle.gradient("world").ignoresSafeArea())
        .preferredColorScheme(.dark)
        .tint(TopicStyle.accent("world"))
        .onChange(of: subscriptions.isPremium) { _, premium in
            if premium { dismiss() }
        }
    }
}

private struct Feature: View {
    let symbol: String
    let text: String

    var body: some View {
        HStack(spacing: 12) {
            Image(systemName: symbol)
                .frame(width: 24)
            Text(LocalizedStringKey(text))
                .font(.headline)
        }
    }
}

/// Shown at the end of the free edition, where earlier editions would follow.
struct PremiumTeaserPage: View {
    let onUnlock: () -> Void

    var body: some View {
        ZStack {
            TopicStyle.gradient("world")
            VStack(spacing: 18) {
                Image(systemName: "lock.fill")
                    .font(.system(size: 52))
                Text("You're up to date")
                    .font(.title.bold())
                Text("Earlier editions are part of Daily Brief Premium. Keep scrolling back through the news you missed.")
                    .multilineTextAlignment(.center)
                    .foregroundStyle(.white.opacity(0.8))
                    .padding(.horizontal, 32)
                Button(action: onUnlock) {
                    Text("See Premium")
                        .font(.headline)
                        .padding(.horizontal, 24)
                        .padding(.vertical, 12)
                        .background(.white, in: Capsule())
                        .foregroundStyle(.black)
                }
            }
            .foregroundStyle(.white)
        }
    }
}
