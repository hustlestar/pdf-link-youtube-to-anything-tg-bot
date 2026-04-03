import SwiftUI

struct TagBadge: View {
    let name: String
    var isSelected: Bool = false
    var onTap: (() -> Void)? = nil

    var body: some View {
        Text(name)
            .font(.caption)
            .fontWeight(.medium)
            .padding(.horizontal, Spacing.xs)
            .padding(.vertical, Spacing.xxs)
            .foregroundStyle(isSelected ? Color.accentCyan : Color.textSecondary)
            .background(isSelected ? Color.accentCyan.opacity(0.12) : Color.surfaceSecondary)
            .clipShape(Capsule())
            .overlay(Capsule().stroke(isSelected ? Color.accentCyan.opacity(0.4) : Color.borderColor, lineWidth: 0.5))
            .onTapGesture { onTap?() }
    }
}
