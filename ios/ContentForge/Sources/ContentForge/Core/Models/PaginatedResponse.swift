import Foundation

// MARK: - PaginatedResponse

/// Generic paginated response wrapper for list endpoints.
struct PaginatedResponse<T: Codable>: Codable {
    let items: [T]
    let total: Int
    let page: Int
    let pageSize: Int
}
