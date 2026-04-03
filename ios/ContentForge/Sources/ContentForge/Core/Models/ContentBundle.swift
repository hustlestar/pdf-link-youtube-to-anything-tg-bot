import Foundation

// MARK: - ContentBundle

/// Maps to backend BundleResponse.
/// Named ContentBundle to avoid clash with Swift.Bundle.
struct ContentBundle: Codable, Identifiable, Hashable {
    let id: String
    let userId: Int
    let name: String?
    let contentIds: [String]
    let createdAt: String
    let updatedAt: String
}
