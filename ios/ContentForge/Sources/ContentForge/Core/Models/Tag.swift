import Foundation

// MARK: - Tag

struct Tag: Codable, Identifiable, Hashable {
    let id: String
    let name: String
    let createdAt: String
    let usageCount: Int
}

// MARK: - TagsListResponse

struct TagsListResponse: Codable {
    let tags: [Tag]
    let total: Int
}
