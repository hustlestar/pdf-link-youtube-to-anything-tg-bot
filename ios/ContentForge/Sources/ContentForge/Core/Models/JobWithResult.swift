import Foundation

// MARK: - JobWithResult

/// Maps to backend JobWithResultResponse.
/// Extends Job fields with the full result text.
struct JobWithResult: Codable, Identifiable {
    let id: String
    let contentId: String?
    let processingType: String
    let status: String
    let resultPath: String?
    let userPrompt: String?
    let outputLanguage: String
    let errorMessage: String?
    let userId: Int
    let createdAt: String
    let updatedAt: String
    let bundleId: String?
    let contentIds: [String]?
    let result: String?
}
