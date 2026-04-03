import SwiftUI

// MARK: - Content Row (List layout)

struct ContentRow: View {
    let item: ContentItem

    @Environment(AppState.self) private var appState

    private var displayStatus: ContentDisplayStatus {
        item.displayStatus(
            viewedIds: appState.viewedContentIds,
            activeJobContentIds: appState.activeJobContentIds
        )
    }

    var body: some View {
        HStack(spacing: 0) {
            // Left accent bar indicating lifecycle status
            Capsule()
                .fill(displayStatus.borderColor)
                .frame(width: 3, height: 30)
                .padding(.trailing, Spacing.xs)

            SourceTypeIcon(sourceType: item.sourceType, size: 24)

            VStack(alignment: .leading, spacing: 1) {
                Text(item.title)
                    .font(.footnote)
                    .fontWeight(.medium)
                    .foregroundStyle(Color.textPrimary)
                    .lineLimit(1)

                HStack(spacing: Spacing.xxs) {
                    if item.charCount > 0 {
                        Text("\(item.charCount.formatted()) chars")
                    }
                    Text(item.createdAt.formattedRelative)
                }
                .font(.caption2)
                .foregroundStyle(Color.textTertiary)
            }
            .padding(.leading, Spacing.xs)

            Spacer()

            StatusBadge(status: item.processingStatus)
        }
    }
}

// MARK: - Content Card (Grid layout)

struct ContentCard: View {
    let item: ContentItem

    @Environment(AppState.self) private var appState

    private var displayStatus: ContentDisplayStatus {
        item.displayStatus(
            viewedIds: appState.viewedContentIds,
            activeJobContentIds: appState.activeJobContentIds
        )
    }

    var body: some View {
        VStack(alignment: .leading, spacing: Spacing.xs) {
            // Header
            HStack {
                SourceTypeIcon(sourceType: item.sourceType, size: 36)
                Spacer()
                StatusBadge(status: item.processingStatus)
            }

            // Title
            Text(item.title)
                .font(.headline)
                .fontWeight(.semibold)
                .foregroundStyle(Color.textPrimary)
                .lineLimit(2)

            // Char count
            if item.charCount > 0 {
                Text("\(item.charCount.formatted()) chars")
                    .font(.caption)
                    .foregroundStyle(Color.textTertiary)
            }

            // Tags
            if !item.tags.isEmpty {
                tagsRow
            }

            Spacer(minLength: 0)

            // Date + gradient strip
            VStack(spacing: Spacing.xs) {
                Text(item.createdAt.formattedRelative)
                    .font(.caption2)
                    .foregroundStyle(Color.textTertiary)
                    .frame(maxWidth: .infinity, alignment: .leading)

                // Gradient accent strip
                LinearGradient.neonGradient
                    .frame(height: 2)
                    .clipShape(Capsule())
            }
        }
        .padding(Spacing.md)
        .background(Color.surfacePrimary.opacity(0.85))
        .clipShape(RoundedRectangle(cornerRadius: Radius.lg))
        .overlay(
            RoundedRectangle(cornerRadius: Radius.lg)
                .stroke(displayStatus.borderColor, lineWidth: 2)
        )
    }

    private var tagsRow: some View {
        FlowLayout(spacing: Spacing.xxs) {
            ForEach(item.tags.prefix(3), id: \.self) { tag in
                TagBadge(name: tag)
            }
            if item.tags.count > 3 {
                Text("+\(item.tags.count - 3)")
                    .font(.caption2)
                    .foregroundStyle(Color.textTertiary)
            }
        }
    }
}

// MARK: - Offline Queue Row (List layout)

struct OfflineQueueRow: View {
    let item: OfflineQueueItem

    var body: some View {
        HStack(spacing: 0) {
            Capsule()
                .fill(Color.black)
                .frame(width: 3, height: 30)
                .padding(.trailing, Spacing.xs)

            Image(systemName: item.sourceTypeEnum?.systemImage ?? "link")
                .font(.body)
                .foregroundStyle(Color.textTertiary)
                .frame(width: 24, height: 24)

            VStack(alignment: .leading, spacing: 1) {
                Text(item.displayTitle)
                    .font(.footnote)
                    .fontWeight(.medium)
                    .foregroundStyle(Color.textPrimary)
                    .lineLimit(1)
                Text("Queued — waiting for connection")
                    .font(.caption2)
                    .foregroundStyle(Color.textTertiary)
            }
            .padding(.leading, Spacing.xs)

            Spacer()

            HStack(spacing: Spacing.xxs) {
                Image(systemName: "wifi.slash")
                    .font(.caption2)
                Text("Offline")
                    .font(.caption)
                    .fontWeight(.semibold)
            }
            .foregroundStyle(.black)
            .padding(.horizontal, Spacing.xs)
            .padding(.vertical, Spacing.xxs)
            .background(Color.black.opacity(0.08))
            .clipShape(Capsule())
            .overlay(Capsule().stroke(Color.black.opacity(0.25), lineWidth: 0.5))
        }
    }
}

// MARK: - Offline Queue Card (Grid layout)

struct OfflineQueueCard: View {
    let item: OfflineQueueItem

    var body: some View {
        VStack(alignment: .leading, spacing: Spacing.xs) {
            HStack {
                Image(systemName: item.sourceTypeEnum?.systemImage ?? "link")
                    .font(.title2)
                    .foregroundStyle(Color.textTertiary)
                Spacer()
                HStack(spacing: Spacing.xxs) {
                    Image(systemName: "wifi.slash")
                        .font(.caption2)
                    Text("Offline")
                        .font(.caption)
                        .fontWeight(.semibold)
                }
                .foregroundStyle(.black)
                .padding(.horizontal, Spacing.xs)
                .padding(.vertical, Spacing.xxs)
                .background(Color.black.opacity(0.08))
                .clipShape(Capsule())
                .overlay(Capsule().stroke(Color.black.opacity(0.25), lineWidth: 0.5))
            }

            Text(item.displayTitle)
                .font(.headline)
                .fontWeight(.semibold)
                .foregroundStyle(Color.textPrimary)
                .lineLimit(2)

            Text("Queued — will sync when connected")
                .font(.caption)
                .foregroundStyle(Color.textTertiary)

            Spacer(minLength: 0)

            Text(item.addedAt.formattedRelative)
                .font(.caption2)
                .foregroundStyle(Color.textTertiary)
                .frame(maxWidth: .infinity, alignment: .leading)
        }
        .padding(Spacing.md)
        .background(Color.surfacePrimary.opacity(0.85))
        .clipShape(RoundedRectangle(cornerRadius: Radius.lg))
        .overlay(
            RoundedRectangle(cornerRadius: Radius.lg)
                .stroke(Color.black, lineWidth: 2)
        )
    }
}

// MARK: - FlowLayout

struct FlowLayout: Layout {
    var spacing: CGFloat = Spacing.xxs

    func sizeThatFits(proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) -> CGSize {
        let result = arrange(proposal: proposal, subviews: subviews)
        return result.size
    }

    func placeSubviews(in bounds: CGRect, proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) {
        let result = arrange(proposal: ProposedViewSize(width: bounds.width, height: bounds.height), subviews: subviews)
        for (index, position) in result.positions.enumerated() {
            subviews[index].place(at: CGPoint(x: bounds.minX + position.x, y: bounds.minY + position.y), proposal: .unspecified)
        }
    }

    private func arrange(proposal: ProposedViewSize, subviews: Subviews) -> (size: CGSize, positions: [CGPoint]) {
        let maxWidth = proposal.width ?? .infinity
        var positions: [CGPoint] = []
        var x: CGFloat = 0
        var y: CGFloat = 0
        var rowHeight: CGFloat = 0

        for subview in subviews {
            let size = subview.sizeThatFits(.unspecified)
            if x + size.width > maxWidth, x > 0 {
                x = 0
                y += rowHeight + spacing
                rowHeight = 0
            }
            positions.append(CGPoint(x: x, y: y))
            rowHeight = max(rowHeight, size.height)
            x += size.width + spacing
        }

        return (CGSize(width: maxWidth, height: y + rowHeight), positions)
    }
}
