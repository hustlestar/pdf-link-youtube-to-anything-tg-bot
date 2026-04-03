import Foundation

// MARK: - APIPath

/// Centralized endpoint path constants for the ContentForge API.
enum APIPath {

    // MARK: - Health

    static let health = "/api/health"
    static let healthDB = "/api/health/db"
    static let healthStorage = "/api/health/storage"

    // MARK: - Content

    static let content = "/api/v1/content"

    static func content(_ id: String) -> String { "/api/v1/content/\(id)" }
    static func contentText(_ id: String) -> String { "/api/v1/content/\(id)/text" }
    static func contentLanguage(_ id: String) -> String { "/api/v1/content/\(id)/language" }
    static let contentFromURL = "/api/v1/content/from-url"
    static let contentUpload = "/api/v1/content/upload"

    // MARK: - Processing Jobs

    static let jobs = "/api/v1/processing/jobs"

    static func job(_ id: String) -> String { "/api/v1/processing/jobs/\(id)" }
    static func jobResult(_ id: String) -> String { "/api/v1/processing/jobs/\(id)/result" }
    static func jobRetry(_ id: String) -> String { "/api/v1/processing/jobs/\(id)/retry" }

    // MARK: - Bundles

    static let bundles = "/api/v1/bundles"

    static func bundle(_ id: String) -> String { "/api/v1/bundles/\(id)" }
    static func bundleProcess(_ id: String) -> String { "/api/v1/bundles/\(id)/process" }
    static func bundleAttempts(_ id: String) -> String { "/api/v1/bundles/\(id)/attempts" }
    static func attempt(_ id: String) -> String { "/api/v1/bundles/attempts/\(id)" }

    static func attemptDiff(_ id1: String, _ id2: String) -> String {
        "/api/v1/bundles/attempts/\(id1)/diff/\(id2)"
    }

    // MARK: - Projects

    static let projects = "/api/v1/projects"

    static func project(_ id: String) -> String { "/api/v1/projects/\(id)" }

    static func projectContent(_ projectId: String, _ contentId: String) -> String {
        "/api/v1/projects/\(projectId)/content/\(contentId)"
    }

    // MARK: - Auth

    static let authApple = "/api/v1/auth/apple"
    static let authTelegram = "/api/v1/auth/telegram"
    static let authLinkTelegram = "/api/v1/auth/link-telegram"
    static let authMe = "/api/v1/auth/me"

    // MARK: - Tags & Prompts

    static let tags = "/api/v1/tags"
    static let prompts = "/api/v1/prompts"
}
