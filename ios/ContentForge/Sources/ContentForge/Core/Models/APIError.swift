import Foundation

// MARK: - APIError

enum APIError: LocalizedError {
    case invalidURL
    case httpError(statusCode: Int, message: String?)
    case decodingError(Error)
    case networkError(Error)
    case unauthorized
    case notFound
    case serverError
    case noData

    var errorDescription: String? {
        switch self {
        case .invalidURL:
            "Invalid URL"
        case .httpError(let code, let msg):
            "HTTP \(code): \(msg ?? "Unknown error")"
        case .decodingError(let err):
            "Decoding error: \(err.localizedDescription)"
        case .networkError(let err):
            "Network error: \(err.localizedDescription)"
        case .unauthorized:
            "Unauthorized -- check your API key"
        case .notFound:
            "Not found"
        case .serverError:
            "Server error"
        case .noData:
            "No data received"
        }
    }
}
