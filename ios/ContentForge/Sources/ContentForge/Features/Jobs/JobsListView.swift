import SwiftUI

// MARK: - JobsListView

/// List of all processing jobs with status filtering, pagination, and retry.
struct JobsListView: View {

    @Environment(AppState.self) private var appState

    // MARK: - State

    @State private var jobs: [Job] = []
    @State private var currentPage = 1
    @State private var totalItems = 0
    @State private var isLoading = false
    @State private var error: String?

    // MARK: - Constants

    private let pageSize = 20

    // MARK: - Computed

    private var totalPages: Int {
        max(1, (totalItems + pageSize - 1) / pageSize)
    }

    // MARK: - Body

    var body: some View {
        ZStack {
            Color.appBackground.ignoresSafeArea()

            Group {
                if isLoading && jobs.isEmpty {
                    ProgressView("Loading...")
                        .tint(Color.accentCyan)
                        .foregroundStyle(Color.textSecondary)
                } else if let error, jobs.isEmpty {
                    EmptyStateView(
                        systemImage: "exclamationmark.triangle",
                        title: "Error",
                        message: error,
                        actionTitle: "Retry"
                    ) {
                        Task { await loadJobs() }
                    }
                } else if jobs.isEmpty {
                    EmptyStateView(
                        systemImage: "bolt.fill",
                        title: "No Jobs Yet",
                        message: "Processing jobs will appear here when you process content with AI"
                    )
                } else {
                    jobsList
                }
            }
        }
        .navigationTitle("Jobs")
        .navigationDestination(for: Job.self) { job in
            JobDetailView(jobId: job.id)
        }
        .toolbar {
            ToolbarItem(placement: .navigationBarLeading) {
                Button {
                    appState.isSettingsPresented = true
                } label: {
                    Image(systemName: "gearshape.fill")
                        .foregroundStyle(Color.textSecondary)
                }
            }
        }
        .task { await loadJobs() }
    }

    // MARK: - Subviews

    private var jobsList: some View {
        List {
            ForEach(jobs) { job in
                NavigationLink(value: job) {
                    jobRow(job)
                }
                .listRowBackground(Color.surfacePrimary)
            }

            if totalItems > pageSize {
                paginationControls
            }
        }
        .listStyle(.plain)
        .scrollContentBackground(.hidden)
        .background(Color.appBackground)
        .refreshable { await loadJobs() }
    }

    private func jobRow(_ job: Job) -> some View {
        HStack(spacing: Spacing.sm) {
            StatusBadge(status: job.status)

            VStack(alignment: .leading, spacing: 2) {
                Text(
                    job.processingType
                        .replacingOccurrences(of: "_", with: " ")
                        .capitalized
                )
                .font(.subheadline)
                .fontWeight(.medium)
                .foregroundStyle(Color.textPrimary)

                Text(job.createdAt.formattedRelative)
                    .font(.caption)
                    .foregroundStyle(Color.textTertiary)
            }

            Spacer()

            LanguageBadge(language: job.outputLanguage)

            if job.status == "failed" {
                Button {
                    Task { await retryJob(job) }
                } label: {
                    Image(systemName: "arrow.clockwise")
                        .foregroundStyle(Color.accentYellow)
                }
                .buttonStyle(.plain)
            }
        }
        .padding(.vertical, Spacing.xxs)
    }

    @ViewBuilder
    private var paginationControls: some View {
        HStack {
            Button("Previous") {
                currentPage -= 1
                Task { await loadJobs() }
            }
            .foregroundStyle(Color.accentCyan)
            .disabled(currentPage <= 1)

            Spacer()

            Text("Page \(currentPage) of \(totalPages)")
                .font(.caption)
                .foregroundStyle(Color.textSecondary)

            Spacer()

            Button("Next") {
                currentPage += 1
                Task { await loadJobs() }
            }
            .foregroundStyle(Color.accentCyan)
            .disabled(currentPage >= totalPages)
        }
        .padding(.vertical, Spacing.xxs)
        .listRowBackground(Color.surfacePrimary)
    }

    // MARK: - Actions

    @MainActor
    private func loadJobs() async {
        isLoading = true
        error = nil
        do {
            let response = try await JobService.shared.listJobs(
                page: currentPage,
                pageSize: pageSize
            )
            jobs = response.items
            totalItems = response.total
        } catch {
            self.error = error.localizedDescription
        }
        isLoading = false
    }

    @MainActor
    private func retryJob(_ job: Job) async {
        do {
            let retried = try await JobService.shared.retryJob(id: job.id)
            if let index = jobs.firstIndex(where: { $0.id == job.id }) {
                jobs[index] = retried
            }
            appState.showToast("Job restarted")
        } catch {
            appState.showToast("Retry failed: \(error.localizedDescription)", isError: true)
        }
    }
}
