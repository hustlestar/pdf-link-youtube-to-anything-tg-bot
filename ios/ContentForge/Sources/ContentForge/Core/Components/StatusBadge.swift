import SwiftUI

struct StatusBadge: View {
    let status: String

    private var config: (color: Color, icon: String) {
        switch status {
        case "completed": (.accentGreen, "checkmark.circle.fill")
        case "failed": (.accentRed, "xmark.circle.fill")
        case "processing": (.accentCyan, "arrow.triangle.2.circlepath")
        case "pending": (.accentYellow, "clock.fill")
        default: (.textTertiary, "questionmark.circle")
        }
    }

    var body: some View {
        if status == "completed" {
            Image(systemName: config.icon)
                .font(.body)
                .foregroundStyle(config.color)
        } else {
            HStack(spacing: Spacing.xxs) {
                Image(systemName: config.icon)
                    .font(.caption2)
                Text(status.capitalized)
                    .font(.caption)
                    .fontWeight(.semibold)
            }
            .foregroundStyle(config.color)
            .padding(.horizontal, Spacing.xs)
            .padding(.vertical, Spacing.xxs)
            .background(config.color.opacity(0.15))
            .clipShape(Capsule())
            .overlay(Capsule().stroke(config.color.opacity(0.3), lineWidth: 0.5))
        }
    }
}
