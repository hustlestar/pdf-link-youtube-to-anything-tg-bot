import SwiftUI
import MarkdownUI

struct MarkdownResultView: View {
    let content: String

    var body: some View {
        VStack(alignment: .leading, spacing: Spacing.sm) {
            HStack {
                Spacer()
                Button {
                    UIPasteboard.general.string = content
                } label: {
                    Label("Copy", systemImage: "doc.on.doc")
                        .font(.caption)
                        .foregroundStyle(Color.accentCyan)
                }
                ShareLink(item: content) {
                    Label("Share", systemImage: "square.and.arrow.up")
                        .font(.caption)
                        .foregroundStyle(Color.accentCyan)
                }
            }

            Markdown(content)
                .markdownTheme(.gitHub)
                .markdownTextStyle {
                    ForegroundColor(.textPrimary)
                }
                .textSelection(.enabled)
        }
        .padding(Spacing.md)
        .glassCard()
    }
}
