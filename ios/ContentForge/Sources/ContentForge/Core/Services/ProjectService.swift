import Foundation

// MARK: - ProjectService

/// Manages project CRUD operations: list, create, update, delete.
@Observable
final class ProjectService {

    // MARK: - Singleton

    static let shared = ProjectService()

    private init() {}

    // MARK: - Private Properties

    private let api = APIClient.shared

    // MARK: - Endpoints

    func listProjects(page: Int = 1, pageSize: Int = 50) async throws -> PaginatedResponse<Project> {
        try await api.get(APIPath.projects, query: ["page": "\(page)", "page_size": "\(pageSize)"])
    }

    func createProject(_ request: ProjectCreate) async throws -> Project {
        try await api.post(APIPath.projects, body: request)
    }

    func updateProject(id: String, request: ProjectUpdate) async throws -> Project {
        try await api.put(APIPath.project(id), body: request)
    }

    func deleteProject(id: String) async throws {
        try await api.delete(APIPath.project(id))
    }

    func addContent(projectId: String, contentId: String) async throws {
        try await api.post(APIPath.projectContent(projectId, contentId))
    }

    func removeContent(projectId: String, contentId: String) async throws {
        try await api.delete(APIPath.projectContent(projectId, contentId))
    }
}
