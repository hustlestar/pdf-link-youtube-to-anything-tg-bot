import SwiftUI

struct ProcessingTypeSelector: View {
    @Binding var selected: ProcessingType

    var body: some View {
        VStack(spacing: 0) {
            ForEach(ProcessingType.allCases) { type in
                typeRow(type)
                if type != ProcessingType.allCases.last {
                    Divider()
                        .background(Color.borderColor)
                        .padding(.leading, 44)
                }
            }
        }
        .glassCard(cornerRadius: Radius.md)
    }

    private func typeRow(_ type: ProcessingType) -> some View {
        Button {
            selected = type
        } label: {
            HStack(spacing: Spacing.sm) {
                Circle()
                    .fill(selected == type ? Color.accentCyan : Color.clear)
                    .frame(width: 8, height: 8)
                    .padding(Spacing.xxs)
                    .overlay(Circle().stroke(selected == type ? Color.accentCyan : Color.textTertiary, lineWidth: 1.5))

                Text(type.displayName)
                    .font(.subheadline)
                    .fontWeight(selected == type ? .semibold : .regular)
                    .foregroundStyle(selected == type ? Color.textPrimary : Color.textSecondary)

                Spacer()
            }
            .padding(.vertical, Spacing.sm)
            .padding(.horizontal, Spacing.md)
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
    }
}
