import SwiftUI

struct SourceTypeIcon: View {
    let sourceType: String
    var size: CGFloat = 32

    private var source: SourceType? { SourceType(rawValue: sourceType) }

    private var iconColor: Color {
        switch source {
        case .youtube: .accentRed
        case .web: .accentCyan
        case .pdfUrl, .pdfUpload: .accentYellow
        case nil: .textTertiary
        }
    }

    var body: some View {
        Image(systemName: source?.systemImage ?? "doc")
            .font(.system(size: size * 0.45))
            .foregroundStyle(iconColor)
            .frame(width: size, height: size)
            .background(iconColor.opacity(0.12))
            .clipShape(Circle())
            .neonGlow(iconColor, radius: 6)
    }
}
