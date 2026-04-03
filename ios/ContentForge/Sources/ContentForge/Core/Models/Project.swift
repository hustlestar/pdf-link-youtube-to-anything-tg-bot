import Foundation

// MARK: - Project

/// Maps to backend ProjectResponse from `/api/v1/projects`.
struct Project: Codable, Identifiable, Hashable {
    let id: String
    let userId: Int?
    let name: String
    let description: String?
    let contentCount: Int
    let createdAt: String
    let updatedAt: String
}

// MARK: - ProjectCreate

struct ProjectCreate: Codable {
    let name: String
    let description: String?
}

// MARK: - ProjectUpdate

struct ProjectUpdate: Codable {
    var name: String?
    var description: String?
}
