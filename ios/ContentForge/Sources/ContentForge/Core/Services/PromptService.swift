import Foundation

// MARK: - PromptService

/// Fetches system prompt templates from the backend.
@Observable
final class PromptService {

    // MARK: - Singleton

    static let shared = PromptService()

    private init() {}

    // MARK: - Endpoints

    func getSystemPrompts(language: String = "en") async throws -> [String: [String: String]] {
        try await APIClient.shared.get(APIPath.prompts, query: ["language": language])
    }
}
