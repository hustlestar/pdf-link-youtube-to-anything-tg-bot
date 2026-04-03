import SwiftUI

struct LanguageBadge: View {
    let language: String

    private var lang: OutputLanguage? { OutputLanguage(rawValue: language) }

    var body: some View {
        HStack(spacing: 3) {
            Text(lang?.flag ?? "")
            Text(language.uppercased())
                .font(.caption2)
                .fontWeight(.bold)
                .foregroundStyle(Color.textSecondary)
        }
        .padding(.horizontal, Spacing.xs)
        .padding(.vertical, Spacing.xxs)
        .background(Color.surfaceSecondary)
        .clipShape(RoundedRectangle(cornerRadius: Radius.sm))
        .overlay(RoundedRectangle(cornerRadius: Radius.sm).stroke(Color.borderColor, lineWidth: 0.5))
    }
}
