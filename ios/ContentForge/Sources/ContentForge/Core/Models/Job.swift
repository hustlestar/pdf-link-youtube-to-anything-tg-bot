import Foundation

// MARK: - Job

/// Maps to backend JobResponse.
struct Job: Codable, Identifiable, Hashable {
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

    // MARK: - Computed Properties

    var statusEnum: JobStatus? {
        JobStatus(rawValue: status)
    }

    var processingTypeEnum: ProcessingType? {
        ProcessingType(rawValue: processingType)
    }

    var isActive: Bool {
        status == "pending" || status == "processing"
    }
}
