import Foundation

// MARK: - TagService

/// Fetches available tags from the backend.
@Observable
final class TagService {

    // MARK: - Singleton

    static let shared = TagService()

    private init() {}

    // MARK: - Endpoints

    func getTags() async throws -> TagsListResponse {
        try await APIClient.shared.get(APIPath.tags)
    }
}
