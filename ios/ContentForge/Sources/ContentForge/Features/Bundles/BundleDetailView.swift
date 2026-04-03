import SwiftUI

// MARK: - BundleDetailView

/// Full bundle detail with editable name, content items, processing history, and attempt comparison.
struct BundleDetailView: View {

    let bundleId: String

    @Environment(AppState.self) private var appState
    @Environment(\.dismiss) private var dismiss

    // MARK: - State

    @State private var bundle: BundleDetail?
    @State private var attempts: [BundleAttempt] = []
    @State private var isLoading = true
    @State private var error: String?
    @State private var editingName = ""
    @State private var showProcessSheet = false
    @State private var selectedAttemptIds: Set<String> = []
    @State private var showDiffSheet = false
    @State private var showDeleteConfirmation = false
    @State private var isSavingName = false

    // MARK: - Computed

    private var sortedAttemptIds: [String] {
        let selected = selectedAttemptIds
        return attempts
            .filter { selected.contains($0.id) }
            .sorted { $0.attemptNumber < $1.attemptNumber }
            .map(\.id)
    }

    private var canCompare: Bool {
        selectedAttemptIds.count == 2
    }

    // MARK: - Body

    var body: some View {
        Group {
            if isLoading {
                ProgressView("Loading...")
                    .tint(Color.accentCyan)
                    .foregroundStyle(Color.textSecondary)
            } else if let error {
                errorState(error)
            } else if let bundle {
                scrollContent(bundle)
            }
        }
        .background(Color.appBackground)
        .navigationTitle(bundle?.name ?? "Bundle")
        .navigationBarTitleDisplayMode(.inline)
        .sheet(isPresented: $showProcessSheet) {
            BundleConfigSheet(bundleId: bundleId)
                .onDisappear {
                    Task { await loadAttempts() }
                }
        }
        .sheet(isPresented: $showDiffSheet) {
            diffSheet
        }
        .alert("Delete Bundle", isPresented: $showDeleteConfirmation) {
            Button("Delete", role: .destructive) {
                Task { await deleteBundle() }
            }
            Button("Cancel", role: .cancel) {}
        } message: {
            Text("Are you sure you want to delete this bundle? This action cannot be undone.")
        }
        .task { await loadAll() }
    }

    // MARK: - Diff Sheet Builder

    @ViewBuilder
    private var diffSheet: some View {
        let ids = sortedAttemptIds
        if ids.count == 2 {
            BundleDiffSheet(attemptId1: ids[0], attemptId2: ids[1])
        }
    }

    // MARK: - Error State

    private func errorState(_ message: String) -> some View {
        EmptyStateView(
            systemImage: "exclamationmark.triangle",
            title: "Error",
            message: message,
            actionTitle: "Retry"
        ) {
            Task { await loadAll() }
        }
    }

    // MARK: - Main Content

    private func scrollContent(_ detail: BundleDetail) -> some View {
        ScrollView {
            VStack(alignment: .leading, spacing: Spacing.lg) {
                headerSection(detail)
                actionButtonsSection
                contentItemsSection(detail)
                processingHistorySection
            }
            .padding(.vertical)
        }
        .background(Color.appBackground)
        .refreshable { await loadAll() }
    }

    // MARK: - Header

    private func headerSection(_ detail: BundleDetail) -> some View {
        VStack(alignment: .leading, spacing: Spacing.sm) {
            nameField
            headerMetadata(detail)
        }
        .padding(Spacing.md)
        .glassCard(cornerRadius: Radius.md)
        .padding(.horizontal)
    }

    private var nameField: some View {
        HStack {
            TextField("Bundle Name", text: $editingName)
                .font(.title3)
                .fontWeight(.semibold)
                .foregroundStyle(Color.textPrimary)
                .textFieldStyle(.plain)
                .onSubmit { Task { await saveName() } }

            if isSavingName {
                ProgressView()
                    .controlSize(.small)
                    .tint(Color.accentCyan)
            }
        }
    }

    private func headerMetadata(_ detail: BundleDetail) -> some View {
        HStack(spacing: Spacing.sm) {
            let itemCount = detail.contentIds.count
            Label("\(itemCount) item\(itemCount == 1 ? "" : "s")", systemImage: "doc.on.doc")
                .font(.caption)
                .foregroundStyle(Color.textSecondary)

            let attemptCount = detail.attemptCount
            Label("\(attemptCount) attempt\(attemptCount == 1 ? "" : "s")", systemImage: "arrow.triangle.2.circlepath")
                .font(.caption)
                .foregroundStyle(Color.textSecondary)

            Text(detail.createdAt.formattedRelative)
                .font(.caption)
                .foregroundStyle(Color.textTertiary)
        }
    }

    // MARK: - Action Buttons

    private var actionButtonsSection: some View {
        HStack(spacing: Spacing.sm) {
            Button {
                showProcessSheet = true
            } label: {
                Label("Process Again", systemImage: "sparkles")
            }
            .buttonStyle(.neon)

            Button(role: .destructive) {
                showDeleteConfirmation = true
            } label: {
                Label("Delete Bundle", systemImage: "trash")
                    .fontWeight(.medium)
                    .foregroundStyle(Color.accentRed)
            }
            .padding(.horizontal, Spacing.md)
            .padding(.vertical, Spacing.xs)
            .background(Color.accentRed.opacity(0.1))
            .clipShape(RoundedRectangle(cornerRadius: Radius.md))
            .overlay(
                RoundedRectangle(cornerRadius: Radius.md)
                    .stroke(Color.accentRed.opacity(0.3), lineWidth: 1)
            )
        }
        .padding(.horizontal)
    }

    // MARK: - Content Items

    private func contentItemsSection(_ detail: BundleDetail) -> some View {
        VStack(alignment: .leading, spacing: Spacing.xs) {
            Text("Content Items")
                .font(.headline)
                .foregroundStyle(Color.textPrimary)
                .padding(.horizontal)

            if detail.contentItems.isEmpty {
                Text("No content items")
                    .font(.subheadline)
                    .foregroundStyle(Color.textSecondary)
                    .padding(.horizontal)
            } else {
                contentItemsList(detail.contentItems)
            }
        }
    }

    private func contentItemsList(_ items: [ContentItemSummary]) -> some View {
        ForEach(Array(items.enumerated()), id: \.element.id) { index, item in
            contentItemRow(item, number: index + 1)
        }
    }

    private func contentItemRow(_ item: ContentItemSummary, number: Int) -> some View {
        HStack(spacing: Spacing.xs) {
            Text("\(number).")
                .font(.caption)
                .foregroundStyle(Color.textTertiary)
                .frame(width: 24, alignment: .trailing)

            SourceTypeIcon(sourceType: item.sourceType)

            Text(item.title)
                .font(.subheadline)
                .foregroundStyle(Color.textPrimary)
                .lineLimit(1)

            Spacer()
        }
        .padding(.horizontal)
        .padding(.vertical, Spacing.xxs)
    }

    // MARK: - Processing History

    private var processingHistorySection: some View {
        VStack(alignment: .leading, spacing: Spacing.xs) {
            processingHistoryHeader
            attemptsList
        }
    }

    private var processingHistoryHeader: some View {
        HStack {
            Text("Processing History")
                .font(.headline)
                .foregroundStyle(Color.textPrimary)

            Spacer()

            if canCompare {
                Button("Compare Selected") {
                    showDiffSheet = true
                }
                .font(.subheadline)
                .fontWeight(.medium)
                .foregroundStyle(Color.accentCyan)
                .padding(.horizontal, Spacing.sm)
                .padding(.vertical, Spacing.xs)
                .background(Color.accentCyan.opacity(0.1))
                .clipShape(RoundedRectangle(cornerRadius: Radius.sm))
            }
        }
        .padding(.horizontal)
    }

    @ViewBuilder
    private var attemptsList: some View {
        if attempts.isEmpty {
            Text("No processing attempts yet")
                .font(.subheadline)
                .foregroundStyle(Color.textSecondary)
                .padding(.horizontal)
        } else {
            ForEach(attempts) { attempt in
                attemptRow(attempt)
            }
        }
    }

    private func attemptRow(_ attempt: BundleAttempt) -> some View {
        let isSelected = selectedAttemptIds.contains(attempt.id)
        return Button {
            toggleAttemptSelection(attempt.id)
        } label: {
            attemptRowContent(attempt, isSelected: isSelected)
        }
        .buttonStyle(.plain)
    }

    private func attemptRowContent(_ attempt: BundleAttempt, isSelected: Bool) -> some View {
        HStack(alignment: .top, spacing: Spacing.xs) {
            selectionCheckbox(isSelected: isSelected)
            attemptDetails(attempt)
            Spacer()
            attemptTrailing(attempt)
        }
        .padding(Spacing.md)
        .glassCard(cornerRadius: Radius.md)
        .overlay(
            RoundedRectangle(cornerRadius: Radius.md)
                .stroke(isSelected ? Color.accentCyan : Color.clear, lineWidth: 1)
        )
        .padding(.horizontal)
    }

    private func selectionCheckbox(isSelected: Bool) -> some View {
        Image(systemName: isSelected ? "checkmark.circle.fill" : "circle")
            .foregroundStyle(isSelected ? Color.accentCyan : .textTertiary)
            .font(.title3)
    }

    private func attemptDetails(_ attempt: BundleAttempt) -> some View {
        VStack(alignment: .leading, spacing: Spacing.xxs) {
            let label = "Attempt #\(attempt.attemptNumber)"
            Text(label)
                .font(.subheadline)
                .fontWeight(.medium)
                .foregroundStyle(Color.textPrimary)

            attemptMetadataBadges(attempt)

            if let instructions = attempt.customInstructions, !instructions.isEmpty {
                Text(instructions)
                    .font(.caption)
                    .foregroundStyle(Color.textSecondary)
                    .lineLimit(2)
            }
        }
    }

    private func attemptMetadataBadges(_ attempt: BundleAttempt) -> some View {
        HStack(spacing: Spacing.xs) {
            let typeDisplay = attempt.processingType
                .replacingOccurrences(of: "_", with: " ")
                .capitalized
            Text(typeDisplay)
                .font(.caption)
                .foregroundStyle(Color.accentCyan)
                .padding(.horizontal, Spacing.xs)
                .padding(.vertical, 2)
                .background(Color.accentCyan.opacity(0.12))
                .clipShape(RoundedRectangle(cornerRadius: 4))

            LanguageBadge(language: attempt.outputLanguage)
        }
    }

    private func attemptTrailing(_ attempt: BundleAttempt) -> some View {
        VStack(alignment: .trailing, spacing: Spacing.xxs) {
            Text(attempt.createdAt.formattedRelative)
                .font(.caption2)
                .foregroundStyle(Color.textTertiary)

            if let jobId = attempt.jobId {
                NavigationLink(value: jobId) {
                    Text("View Job")
                        .font(.caption2)
                        .foregroundStyle(Color.accentCyan)
                }
            }
        }
    }

    // MARK: - Selection

    private func toggleAttemptSelection(_ id: String) {
        if selectedAttemptIds.contains(id) {
            selectedAttemptIds.remove(id)
        } else {
            if selectedAttemptIds.count >= 2 {
                // Remove the oldest selection to maintain max 2
                if let first = selectedAttemptIds.first {
                    selectedAttemptIds.remove(first)
                }
            }
            selectedAttemptIds.insert(id)
        }
    }

    // MARK: - Data Loading

    @MainActor
    private func loadAll() async {
        isLoading = true
        error = nil
        do {
            async let bundleTask = BundleService.shared.getBundle(id: bundleId)
            async let attemptsTask = BundleService.shared.getBundleAttempts(bundleId: bundleId)

            let loadedBundle = try await bundleTask
            let loadedAttempts = try await attemptsTask

            bundle = loadedBundle
            attempts = loadedAttempts
            editingName = loadedBundle.name ?? ""
            isLoading = false
        } catch {
            self.error = error.localizedDescription
            isLoading = false
        }
    }

    @MainActor
    private func loadAttempts() async {
        do {
            attempts = try await BundleService.shared.getBundleAttempts(bundleId: bundleId)
        } catch {
            appState.showToast("Failed to load attempts: \(error.localizedDescription)", isError: true)
        }
    }

    @MainActor
    private func saveName() async {
        let trimmed = editingName.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !trimmed.isEmpty else { return }
        guard trimmed != bundle?.name else { return }

        isSavingName = true
        do {
            let request = BundleUpdate(name: trimmed)
            _ = try await BundleService.shared.updateBundle(id: bundleId, request: request)
            bundle = try await BundleService.shared.getBundle(id: bundleId)
            appState.showToast("Name updated")
        } catch {
            appState.showToast("Failed to update name: \(error.localizedDescription)", isError: true)
        }
        isSavingName = false
    }

    @MainActor
    private func deleteBundle() async {
        do {
            try await BundleService.shared.deleteBundle(id: bundleId)
            appState.showToast("Bundle deleted")
            dismiss()
        } catch {
            appState.showToast("Failed to delete: \(error.localizedDescription)", isError: true)
        }
    }
}
