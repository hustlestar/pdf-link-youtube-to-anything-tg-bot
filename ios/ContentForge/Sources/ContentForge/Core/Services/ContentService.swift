import Foundation

// MARK: - ContentService

/// Manages content CRUD operations: list, get, create from URL, upload, update language, delete.
@Observable
final class ContentService {

    // MARK: - Singleton

    static let shared = ContentService()

    private init() {}

    // MARK: - Private Properties

    private let api = APIClient.shared

    // MARK: - Endpoints

    func listContent(page: Int = 1, pageSize: Int = 20, sourceType: String? = nil, projectId: String? = nil) async throws -> PaginatedResponse<ContentItem> {
        var query: [String: String] = ["page": "\(page)", "page_size": "\(pageSize)"]
        if let sourceType { query["source_type"] = sourceType }
        if let projectId { query["project_id"] = projectId }
        return try await api.get(APIPath.content, query: query)
    }

    func getContent(id: String) async throws -> ContentItem {
        try await api.get(APIPath.content(id))
    }

    func getContentWithText(id: String, language: String? = nil) async throws -> ContentWithText {
        var query: [String: String]? = nil
        if let language { query = ["language": language] }
        return try await api.get(APIPath.contentText(id), query: query)
    }

    func createFromURL(_ request: ContentCreateFromURL) async throws -> ContentItem {
        try await api.post(APIPath.contentFromURL, body: request)
    }

    func uploadPDF(data: Data, fileName: String, forceReprocess: Bool = false) async throws -> ContentItem {
        var query: [String: String]? = nil
        if forceReprocess { query = ["force_reprocess": "true"] }
        return try await api.upload(APIPath.contentUpload, fileData: data, fileName: fileName, query: query)
    }

    func updateLanguage(id: String, language: String) async throws -> ContentItem {
        try await api.patch(APIPath.contentLanguage(id), query: ["language": language])
    }

    func deleteContent(id: String) async throws {
        try await api.delete(APIPath.content(id))
    }
}
