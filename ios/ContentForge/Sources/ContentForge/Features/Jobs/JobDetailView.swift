import SwiftUI

// MARK: - JobDetailView

/// Displays a single job's configuration, status, and AI-generated result.
struct JobDetailView: View {

    let jobId: String

    @Environment(AppState.self) private var appState

    // MARK: - State

    @State private var jobResult: JobWithResult?
    @State private var isLoading = true
    @State private var error: String?

    // MARK: - Services

    private var pollingService: JobPollingService { .shared }

    // MARK: - Body

    var body: some View {
        Group {
            if isLoading {
                ProgressView("Loading...")
                    .tint(Color.accentCyan)
                    .foregroundStyle(Color.textSecondary)
            } else if let error {
                EmptyStateView(
                    systemImage: "exclamationmark.triangle",
                    title: "Error",
                    message: error,
                    actionTitle: "Retry"
                ) {
                    Task { await loadJob() }
                }
            } else if let jobResult {
                scrollContent(jobResult)
            }
        }
        .background(Color.appBackground)
        .navigationTitle("Job Detail")
        .navigationBarTitleDisplayMode(.inline)
        .task {
            await loadJob()
            if jobResult?.status == "pending" || jobResult?.status == "processing" {
                pollingService.startPolling(jobId: jobId)
            }
        }
        .onDisappear {
            pollingService.stopPolling(jobId: jobId)
        }
        .onChange(of: pollingService.polledJobs[jobId]?.status) { _, newStatus in
            guard let newStatus, newStatus != jobResult?.status else { return }
            if newStatus == "completed" || newStatus == "failed" {
                Task { await loadJob() }
            }
        }
    }

    // MARK: - Main Scroll Content

    private func scrollContent(_ job: JobWithResult) -> some View {
        ScrollView {
            VStack(alignment: .leading, spacing: Spacing.md) {
                headerCard(job)
                linksSection(job)
                customInstructionsSection(job)
                errorSection(job)
                statusSection(job)
                resultSection(job)
            }
            .padding(.vertical)
        }
        .background(Color.appBackground)
    }

    // MARK: - Header Card

    private func headerCard(_ job: JobWithResult) -> some View {
        VStack(alignment: .leading, spacing: Spacing.sm) {
            HStack {
                Text(
                    job.processingType
                        .replacingOccurrences(of: "_", with: " ")
                        .capitalized
                )
                .font(.title3)
                .fontWeight(.semibold)
                .foregroundStyle(Color.textPrimary)

                Spacer()

                StatusBadge(status: job.status)
            }

            HStack(spacing: Spacing.sm) {
                LanguageBadge(language: job.outputLanguage)

                Text(job.createdAt.formattedShortDate)
                    .font(.caption)
                    .foregroundStyle(Color.textTertiary)

                if job.createdAt != job.updatedAt {
                    Text("Updated \(job.updatedAt.formattedRelative)")
                        .font(.caption)
                        .foregroundStyle(Color.textTertiary)
                }
            }
        }
        .padding(Spacing.md)
        .glassCard(cornerRadius: Radius.md)
        .padding(.horizontal)
    }

    // MARK: - Links Section

    @ViewBuilder
    private func linksSection(_ job: JobWithResult) -> some View {
        let hasContent = job.contentId != nil
        let hasBundle = job.bundleId != nil

        if hasContent || hasBundle {
            VStack(alignment: .leading, spacing: Spacing.xs) {
                if let contentId = job.contentId {
                    NavigationLink {
                        ContentDetailView(contentId: contentId)
                    } label: {
                        Label("View Source Content", systemImage: "doc.text")
                            .foregroundStyle(Color.accentCyan)
                    }
                }

                if job.bundleId != nil {
                    Label("View Bundle", systemImage: "archivebox")
                        .foregroundStyle(Color.accentCyan)
                }
            }
            .padding(.horizontal)
        }
    }

    // MARK: - Custom Instructions

    @ViewBuilder
    private func customInstructionsSection(_ job: JobWithResult) -> some View {
        if let prompt = job.userPrompt, !prompt.isEmpty {
            VStack(alignment: .leading, spacing: Spacing.xs) {
                Text("Custom Instructions")
                    .font(.headline)
                    .foregroundStyle(Color.textPrimary)

                Text(prompt)
                    .font(.subheadline)
                    .foregroundStyle(Color.textSecondary)
                    .padding(Spacing.md)
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .background(Color.surfacePrimary)
                    .clipShape(RoundedRectangle(cornerRadius: Radius.sm))
                    .overlay(
                        RoundedRectangle(cornerRadius: Radius.sm)
                            .stroke(Color.borderColor, lineWidth: 0.5)
                    )
            }
            .padding(.horizontal)
        }
    }

    // MARK: - Error Section

    @ViewBuilder
    private func errorSection(_ job: JobWithResult) -> some View {
        if let errorMessage = job.errorMessage, !errorMessage.isEmpty {
            VStack(alignment: .leading, spacing: Spacing.xs) {
                Text("Error")
                    .font(.headline)
                    .foregroundStyle(Color.accentRed)

                Text(errorMessage)
                    .font(.subheadline)
                    .foregroundStyle(Color.accentRed.opacity(0.8))
                    .padding(Spacing.md)
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .background(Color.accentRed.opacity(0.08))
                    .clipShape(RoundedRectangle(cornerRadius: Radius.sm))
                    .overlay(
                        RoundedRectangle(cornerRadius: Radius.sm)
                            .stroke(Color.accentRed.opacity(0.3), lineWidth: 0.5)
                    )
            }
            .padding(.horizontal)
        }
    }

    // MARK: - Status Section (Active / Failed)

    @ViewBuilder
    private func statusSection(_ job: JobWithResult) -> some View {
        if job.status == "pending" || job.status == "processing" {
            VStack(spacing: Spacing.xs) {
                ProgressView()
                    .tint(Color.accentCyan)
                Text("Processing...")
                    .font(.subheadline)
                    .foregroundStyle(Color.textSecondary)
            }
            .frame(maxWidth: .infinity)
            .padding(.vertical, Spacing.xl)
        }

        if job.status == "failed" {
            Button {
                Task { await retryJob() }
            } label: {
                Label("Retry Job", systemImage: "arrow.clockwise")
            }
            .buttonStyle(.neon)
            .padding(.horizontal)
        }
    }

    // MARK: - Result Section

    @ViewBuilder
    private func resultSection(_ job: JobWithResult) -> some View {
        if job.status == "completed", let result = job.result, !result.isEmpty {
            VStack(alignment: .leading, spacing: Spacing.xs) {
                Text("Result")
                    .font(.headline)
                    .foregroundStyle(Color.textPrimary)
                    .padding(.horizontal)

                MarkdownResultView(content: result)
                    .padding(.horizontal)
            }
            .onAppear {
                if let contentId = job.contentId {
                    appState.markViewed(contentId)
                }
            }
        }
    }

    // MARK: - Actions

    @MainActor
    private func loadJob() async {
        isLoading = jobResult == nil
        error = nil
        do {
            jobResult = try await JobService.shared.getJobWithResult(id: jobId)
        } catch {
            self.error = error.localizedDescription
        }
        isLoading = false
    }

    @MainActor
    private func retryJob() async {
        do {
            let retried = try await JobService.shared.retryJob(id: jobId)
            jobResult = JobWithResult(
                id: retried.id,
                contentId: retried.contentId,
                processingType: retried.processingType,
                status: retried.status,
                resultPath: retried.resultPath,
                userPrompt: retried.userPrompt,
                outputLanguage: retried.outputLanguage,
                errorMessage: retried.errorMessage,
                userId: retried.userId,
                createdAt: retried.createdAt,
                updatedAt: retried.updatedAt,
                bundleId: retried.bundleId,
                contentIds: retried.contentIds,
                result: nil
            )
            pollingService.startPolling(jobId: jobId)
            appState.showToast("Job restarted")
        } catch {
            appState.showToast("Retry failed: \(error.localizedDescription)", isError: true)
        }
    }
}
