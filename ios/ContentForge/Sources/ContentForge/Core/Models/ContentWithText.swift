import Foundation

// MARK: - ContentWithText

/// Maps to backend ContentWithTextResponse.
/// Extends ContentItem fields with the full extracted text.
struct ContentWithText: Codable, Identifiable {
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
    let tags: [String]
    let createdAt: String
    let updatedAt: String
    let extractedText: String
}
