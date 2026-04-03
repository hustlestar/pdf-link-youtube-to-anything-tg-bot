import Foundation

// MARK: - JobPollingService

/// Polls active jobs at a regular interval and updates their status.
/// Automatically stops polling when a job reaches a terminal state.
@Observable
final class JobPollingService {

    // MARK: - Singleton

    static let shared = JobPollingService()

    private init() {}

    // MARK: - Constants

    private static let pollInterval: Duration = .seconds(3)
    private static let errorRetryInterval: Duration = .seconds(5)

    // MARK: - Properties

    var polledJobs: [String: Job] = [:]

    private var activeTasks: [String: Task<Void, Never>] = [:]

    // MARK: - Public Methods

    func startPolling(jobId: String) {
        guard activeTasks[jobId] == nil else { return }
        activeTasks[jobId] = Task { @MainActor [weak self] in
            guard let self else { return }
            while !Task.isCancelled {
                do {
                    let job: Job = try await APIClient.shared.get(APIPath.job(jobId))
                    self.polledJobs[jobId] = job
                    if !job.isActive {
                        AppState.shared.activeJobIds.remove(jobId)
                        self.activeTasks.removeValue(forKey: jobId)
                        return
                    }
                    try await Task.sleep(for: Self.pollInterval)
                } catch {
                    try? await Task.sleep(for: Self.errorRetryInterval)
                }
            }
        }
    }

    func stopPolling(jobId: String) {
        activeTasks[jobId]?.cancel()
        activeTasks.removeValue(forKey: jobId)
    }

    func stopAll() {
        activeTasks.values.forEach { $0.cancel() }
        activeTasks.removeAll()
    }
}
