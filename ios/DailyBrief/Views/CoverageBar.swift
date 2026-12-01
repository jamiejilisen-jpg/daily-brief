import SwiftUI

/// Proportion of a story's sources from left / center / right-leaning outlets.
struct CoverageBar: View {
    let coverage: Coverage

    private var segments: [(count: Int, color: Color)] {
        [(coverage.left, LeanColor.left), (coverage.center, LeanColor.center), (coverage.right, LeanColor.right)]
            .filter { $0.count > 0 }
    }

    var body: some View {
        GeometryReader { geo in
            let spacing: CGFloat = 2
            let usable = geo.size.width - spacing * CGFloat(max(segments.count - 1, 0))
            HStack(spacing: spacing) {
                ForEach(Array(segments.enumerated()), id: \.offset) { _, segment in
                    Capsule()
                        .fill(segment.color)
                        .frame(width: usable * CGFloat(segment.count) / CGFloat(max(coverage.total, 1)))
                }
            }
        }
        .frame(height: 6)
        .accessibilityElement()
        .accessibilityLabel("Coverage: \(coverage.left) left, \(coverage.center) center, \(coverage.right) right")
    }
}

enum LeanColor {
    static let left = Color.blue.opacity(0.75)
    static let center = Color.gray.opacity(0.6)
    static let right = Color.red.opacity(0.75)

    static func forBucket(_ bucket: String) -> Color {
        switch bucket {
        case "left": left
        case "right": right
        default: center
        }
    }
}
