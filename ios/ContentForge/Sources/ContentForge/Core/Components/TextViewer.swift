import SwiftUI

struct TextViewer: View {
    let text: String
    var maxHeight: CGFloat? = nil

    var body: some View {
        VStack(alignment: .trailing, spacing: Spacing.xs) {
            Button {
                UIPasteboard.general.string = text
            } label: {
                Label("Copy", systemImage: "doc.on.doc")
                    .font(.caption)
                    .foregroundStyle(Color.accentCyan)
            }

            ScrollView {
                Text(text)
                    .font(.system(.body, design: .monospaced))
                    .foregroundStyle(Color.textSecondary)
                    .textSelection(.enabled)
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .padding(Spacing.md)
            }
            .frame(maxHeight: maxHeight)
            .background(Color.surfaceSecondary)
            .clipShape(RoundedRectangle(cornerRadius: Radius.md))
            .overlay(RoundedRectangle(cornerRadius: Radius.md).stroke(Color.borderColor, lineWidth: 0.5))
        }
    }
}
