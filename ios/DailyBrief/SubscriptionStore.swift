import Foundation
import Observation
import StoreKit

/// Whether this Apple Account has Daily Brief Premium. Apple handles the purchase itself;
/// this only reads the result and keeps it up to date (renewals, cancellations, refunds).
@MainActor
@Observable
final class SubscriptionStore {
    private(set) var isPremium = false

    @ObservationIgnored private var updates: Task<Void, Never>?

    init() {
        guard AppConfig.premiumEnabled else {
            isPremium = true  // Premium is switched off: everyone gets every feature
            return
        }
        #if DEBUG
        // For screenshots and testing: launch with -forcePremium
        if ProcessInfo.processInfo.arguments.contains("-forcePremium") { isPremium = true }
        #endif
        updates = Task { [weak self] in
            for await result in Transaction.updates {
                if case .verified(let transaction) = result {
                    await transaction.finish()
                }
                await self?.refresh()
            }
        }
        Task { await refresh() }
    }

    /// Checks the account's current subscriptions with Apple.
    func refresh() async {
        guard AppConfig.premiumEnabled else { return }
        #if DEBUG
        if ProcessInfo.processInfo.arguments.contains("-forcePremium") { return }
        #endif
        var active = false
        for await result in Transaction.currentEntitlements {
            if case .verified(let transaction) = result,
               AppConfig.premiumProductIDs.contains(transaction.productID),
               transaction.revocationDate == nil {
                active = true
            }
        }
        isPremium = active
    }

    /// "Restore purchases": asks Apple to re-check purchases for this Apple Account.
    func restore() async {
        try? await AppStore.sync()
        await refresh()
    }
}
