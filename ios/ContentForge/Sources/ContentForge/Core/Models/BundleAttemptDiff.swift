import Foundation

// MARK: - BundleAttemptComparison

/// Represents one side of a bundle attempt diff comparison.
struct BundleAttemptComparison: Codable, Hashable {
    let id: String
    let attemptNumber: Int
    let processingType: String
    let outputLanguage: String
    let customInstructions: String?
    let createdAt: String
}

// MARK: - BundleAttemptChanges

/// Flags indicating which fields changed between two attempts.
struct BundleAttemptChanges: Codable, Hashable {
    let processingTypeChanged: Bool
    let languageChanged: Bool
    let customInstructionsChanged: Bool
    let systemPromptChanged: Bool
}

// MARK: - BundleAttemptDiff

/// Maps to backend BundleAttemptDiffResponse.
/// Compares two bundle attempts and highlights changes.
struct BundleAttemptDiff: Codable {
    let attempt1: BundleAttemptComparison
    let attempt2: BundleAttemptComparison
    let changes: BundleAttemptChanges
}
