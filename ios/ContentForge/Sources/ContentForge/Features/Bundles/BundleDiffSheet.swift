import SwiftUI

// MARK: - BundleDiffSheet

/// Comparison sheet showing differences between two bundle processing attempts.
struct BundleDiffSheet: View {

    let attemptId1: String
    let attemptId2: String

    @Environment(\.dismiss) private var dismiss

    // MARK: - State

    @State private var diff: BundleAttemptDiff?
    @State private var isLoading = true
    @State private var error: String?

    // MARK: - Body

    var body: some View {
        NavigationStack {
            Group {
                if isLoading {
                    ProgressView("Loading comparison...")
                        .tint(Color.accentCyan)
                        .foregroundStyle(Color.textSecondary)
                } else if let error {
                    errorState(error)
                } else if let diff {
                    diffContent(diff)
                }
            }
            .background(Color.appBackground)
            .navigationTitle("Compare Attempts")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button("Done") { dismiss() }
                        .foregroundStyle(Color.accentCyan)
                }
            }
            .task { await loadDiff() }
        }
    }

    // MARK: - Error

    private func errorState(_ message: String) -> some View {
        EmptyStateView(
            systemImage: "exclamationmark.triangle",
            title: "Error",
            message: message,
            actionTitle: "Retry"
        ) {
            Task { await loadDiff() }
        }
    }

    // MARK: - Diff Content

    private func diffContent(_ diff: BundleAttemptDiff) -> some View {
        ScrollView {
            VStack(alignment: .leading, spacing: Spacing.lg) {
                changesOverview(diff.changes)
                comparisonColumns(diff)
            }
            .padding(.vertical)
        }
        .background(Color.appBackground)
    }

    // MARK: - Changes Overview

    private func changesOverview(_ changes: BundleAttemptChanges) -> some View {
        VStack(alignment: .leading, spacing: Spacing.xs) {
            Text("Changes Detected")
                .font(.headline)
                .foregroundStyle(Color.textPrimary)
                .padding(.horizontal)

            VStack(spacing: 0) {
                changeRow(label: "Processing Type", changed: changes.processingTypeChanged)
                dividerRow
                changeRow(label: "Language", changed: changes.languageChanged)
                dividerRow
                changeRow(label: "Custom Instructions", changed: changes.customInstructionsChanged)
                dividerRow
                changeRow(label: "System Prompt", changed: changes.systemPromptChanged)
            }
            .glassCard(cornerRadius: Radius.md)
            .padding(.horizontal)
        }
    }

    private var dividerRow: some View {
        Rectangle()
            .fill(Color.borderColor)
            .frame(height: 0.5)
            .padding(.leading)
    }

    private func changeRow(label: String, changed: Bool) -> some View {
        HStack {
            changeIcon(changed: changed)
            Text(label)
                .font(.subheadline)
                .foregroundStyle(Color.textPrimary)
            Spacer()
            changeStatusText(changed: changed)
        }
        .padding(.horizontal)
        .padding(.vertical, Spacing.xs)
    }

    private func changeIcon(changed: Bool) -> some View {
        Image(systemName: changed ? "xmark.circle.fill" : "checkmark.circle.fill")
            .foregroundStyle(changed ? Color.accentYellow : Color.accentGreen)
    }

    private func changeStatusText(changed: Bool) -> some View {
        Text(changed ? "Changed" : "Same")
            .font(.caption)
            .foregroundStyle(changed ? Color.accentYellow : Color.accentGreen)
            .fontWeight(.medium)
    }

    // MARK: - Comparison Columns

    private func comparisonColumns(_ diff: BundleAttemptDiff) -> some View {
        VStack(alignment: .leading, spacing: Spacing.md) {
            Text("Attempt Details")
                .font(.headline)
                .foregroundStyle(Color.textPrimary)
                .padding(.horizontal)

            HStack(alignment: .top, spacing: Spacing.sm) {
                attemptCard(diff.attempt1)
                attemptCard(diff.attempt2)
            }
            .padding(.horizontal)
        }
    }

    private func attemptCard(_ attempt: BundleAttemptComparison) -> some View {
        VStack(alignment: .leading, spacing: Spacing.xs) {
            attemptCardHeader(attempt)
            attemptCardFields(attempt)
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(Spacing.md)
        .glassCard(cornerRadius: Radius.md)
    }

    private func attemptCardHeader(_ attempt: BundleAttemptComparison) -> some View {
        let title = "Attempt #\(attempt.attemptNumber)"
        return Text(title)
            .font(.subheadline)
            .fontWeight(.semibold)
            .foregroundStyle(Color.textPrimary)
    }

    private func attemptCardFields(_ attempt: BundleAttemptComparison) -> some View {
        VStack(alignment: .leading, spacing: Spacing.xs) {
            fieldRow(label: "Type", value: formatProcessingType(attempt.processingType))
            fieldRow(label: "Language", value: attempt.outputLanguage.uppercased())
            instructionsField(attempt.customInstructions)
            fieldRow(label: "Date", value: attempt.createdAt.formattedShortDate)
        }
    }

    private func fieldRow(label: String, value: String) -> some View {
        VStack(alignment: .leading, spacing: 2) {
            Text(label)
                .font(.caption2)
                .foregroundStyle(Color.textTertiary)
                .textCase(.uppercase)
            Text(value)
                .font(.caption)
                .foregroundStyle(Color.textPrimary)
        }
    }

    @ViewBuilder
    private func instructionsField(_ instructions: String?) -> some View {
        VStack(alignment: .leading, spacing: 2) {
            Text("Instructions")
                .font(.caption2)
                .foregroundStyle(Color.textTertiary)
                .textCase(.uppercase)

            let displayText = instructions ?? "None"
            Text(displayText)
                .font(.caption)
                .foregroundStyle(instructions == nil ? Color.textTertiary : Color.textPrimary)
                .lineLimit(3)
        }
    }

    // MARK: - Helpers

    private func formatProcessingType(_ raw: String) -> String {
        raw.replacingOccurrences(of: "_", with: " ").capitalized
    }

    // MARK: - Data Loading

    @MainActor
    private func loadDiff() async {
        isLoading = true
        error = nil
        do {
            diff = try await BundleService.shared.getAttemptDiff(
                id1: attemptId1,
                id2: attemptId2
            )
        } catch {
            self.error = error.localizedDescription
        }
        isLoading = false
    }
}
