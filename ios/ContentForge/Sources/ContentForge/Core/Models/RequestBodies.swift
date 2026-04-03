import Foundation

// MARK: - ContentCreateFromURL

struct ContentCreateFromURL: Codable {
    let url: String
    let sourceType: String
    var forceReprocess: Bool = false
    var targetLanguage: String?
}

// MARK: - JobCreate

struct JobCreate: Codable {
    let contentId: String
    let processingType: String
    var userPrompt: String?
    var outputLanguage: String = "en"
    var executeImmediately: Bool = true
}

// MARK: - BundleCreate

struct BundleCreate: Codable {
    var name: String?
    let contentIds: [String]
}

// MARK: - BundleUpdate

struct BundleUpdate: Codable {
    var name: String?
    var contentIds: [String]?
}

// MARK: - BundleProcessConfig

struct BundleProcessConfig: Codable {
    let processingType: String
    var outputLanguage: String = "en"
    var customInstructions: String?
    let systemPrompt: String
    var userPrompt: String?
    var combinedContentPreview: String?
}
