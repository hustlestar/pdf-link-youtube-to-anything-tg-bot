import Foundation

// MARK: - ContentItemSummary

/// Lightweight content item representation used within bundle details.
struct ContentItemSummary: Codable, Identifiable, Hashable {
    let id: String
    let sourceType: String
    let metadata: [String: AnyCodable]

    var title: String {
        metadata["title"]?.stringValue ?? "Untitled"
    }
}

// MARK: - BundleDetail

/// Maps to backend BundleDetailResponse.
struct BundleDetail: Codable, Identifiable {
    let id: String
    let userId: Int
    let name: String?
    let contentIds: [String]
    let createdAt: String
    let updatedAt: String
    let attemptCount: Int
    let contentItems: [ContentItemSummary]
}
