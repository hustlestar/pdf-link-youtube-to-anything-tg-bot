import Foundation

// MARK: - ContentItem

/// Maps to backend ContentResponse.
struct ContentItem: Codable, Identifiable, Hashable {
    let id: String
    let contentHash: String
    let sourceType: String
    let sourceUrl: String?
    let fileReference: String?
    let extractedTextPath: String
    let extractedTextPaths: [String: String]?
    let metadata: [String: AnyCodable]
    let userId: Int
    let processingStatus: String
    let errorMessage: String?
    let detectedLanguage: String?
    var projectIds: [String]
    let tags: [String]
    let createdAt: String
    let updatedAt: String

    // MARK: - Coding

    init(from decoder: Decoder) throws {
        let container = try decoder.container(keyedBy: CodingKeys.self)
        id = try container.decode(String.self, forKey: .id)
        contentHash = try container.decode(String.self, forKey: .contentHash)
        sourceType = try container.decode(String.self, forKey: .sourceType)
        sourceUrl = try container.decodeIfPresent(String.self, forKey: .sourceUrl)
        fileReference = try container.decodeIfPresent(String.self, forKey: .fileReference)
        extractedTextPath = try container.decode(String.self, forKey: .extractedTextPath)
        extractedTextPaths = try container.decodeIfPresent([String: String].self, forKey: .extractedTextPaths)
        metadata = try container.decode([String: AnyCodable].self, forKey: .metadata)
        userId = try container.decode(Int.self, forKey: .userId)
        processingStatus = try container.decode(String.self, forKey: .processingStatus)
        errorMessage = try container.decodeIfPresent(String.self, forKey: .errorMessage)
        detectedLanguage = try container.decodeIfPresent(String.self, forKey: .detectedLanguage)
        projectIds = try container.decodeIfPresent([String].self, forKey: .projectIds) ?? []
        tags = try container.decode([String].self, forKey: .tags)
        createdAt = try container.decode(String.self, forKey: .createdAt)
        updatedAt = try container.decode(String.self, forKey: .updatedAt)
    }

    // MARK: - Computed Properties

    var title: String {
        metadata["title"]?.stringValue ?? "Untitled"
    }

    var charCount: Int {
        metadata["char_count"]?.intValue ?? 0
    }

    var sourceTypeEnum: SourceType? {
        SourceType(rawValue: sourceType)
    }

    var statusEnum: JobStatus? {
        JobStatus(rawValue: processingStatus)
    }

    // MARK: - Display Status

    /// Computes the visual lifecycle status for display in the library.
    /// Pure function — no AppState dependency.
    func displayStatus(viewedIds: Set<String>, activeJobContentIds: Set<String>) -> ContentDisplayStatus {
        if processingStatus == "failed" { return .failed }
        if activeJobContentIds.contains(id) { return .processing }
        if processingStatus == "pending" || processingStatus == "processing" { return .extracting }
        // processingStatus == "completed"
        return viewedIds.contains(id) ? .viewed : .ready
    }
}
