import Foundation

// MARK: - BundleAttempt

/// Maps to backend BundleAttemptResponse.
struct BundleAttempt: Codable, Identifiable, Hashable {
    let id: String
    let bundleId: String
    let attemptNumber: Int
    let processingType: String
    let outputLanguage: String
    let systemPrompt: String
    let userPrompt: String?
    let combinedContentPreview: String?
    let customInstructions: String?
    let resultPath: String?
    let jobId: String?
    let createdAt: String
}
