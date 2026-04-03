import Foundation

// MARK: - JobService

/// Manages processing job operations: list, get, get with result, create, retry.
@Observable
final class JobService {

    // MARK: - Singleton

    static let shared = JobService()

    private init() {}

    // MARK: - Private Properties

    private let api = APIClient.shared

    // MARK: - Endpoints

    func listJobs(page: Int = 1, pageSize: Int = 20, status: String? = nil, contentId: String? = nil) async throws -> PaginatedResponse<Job> {
        var query: [String: String] = ["page": "\(page)", "page_size": "\(pageSize)"]
        if let status { query["status"] = status }
        if let contentId { query["content_id"] = contentId }
        return try await api.get(APIPath.jobs, query: query)
    }

    func getJob(id: String) async throws -> Job {
        try await api.get(APIPath.job(id))
    }

    func getJobWithResult(id: String) async throws -> JobWithResult {
        try await api.get(APIPath.jobResult(id))
    }

    func createJob(_ request: JobCreate) async throws -> Job {
        try await api.post(APIPath.jobs, body: request)
    }

    func retryJob(id: String) async throws -> Job {
        try await api.postEmpty(APIPath.jobRetry(id))
    }
}
