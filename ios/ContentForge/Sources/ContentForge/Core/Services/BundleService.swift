import Foundation

// MARK: - BundleService

/// Manages content bundle operations: list, get, create, update, delete, process, attempts, diff.
@Observable
final class BundleService {

    // MARK: - Singleton

    static let shared = BundleService()

    private init() {}

    // MARK: - Private Properties

    private let api = APIClient.shared

    // MARK: - Endpoints

    func listBundles(page: Int = 1, pageSize: Int = 20) async throws -> PaginatedResponse<ContentBundle> {
        try await api.get(APIPath.bundles, query: ["page": "\(page)", "page_size": "\(pageSize)"])
    }

    func getBundle(id: String) async throws -> BundleDetail {
        try await api.get(APIPath.bundle(id))
    }

    func createBundle(_ request: BundleCreate) async throws -> ContentBundle {
        try await api.post(APIPath.bundles, body: request)
    }

    func updateBundle(id: String, request: BundleUpdate) async throws -> ContentBundle {
        try await api.put(APIPath.bundle(id), body: request)
    }

    func deleteBundle(id: String) async throws {
        try await api.delete(APIPath.bundle(id))
    }

    func processBundle(id: String, config: BundleProcessConfig) async throws -> BundleAttempt {
        try await api.post(APIPath.bundleProcess(id), body: config)
    }

    func getBundleAttempts(bundleId: String) async throws -> [BundleAttempt] {
        try await api.get(APIPath.bundleAttempts(bundleId))
    }

    func getAttemptDiff(id1: String, id2: String) async throws -> BundleAttemptDiff {
        try await api.get(APIPath.attemptDiff(id1, id2))
    }
}
