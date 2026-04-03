import Foundation

// MARK: - Auth Request Bodies

struct AppleSignInRequest: Encodable {
    let identityToken: String
    let displayName: String?
}

struct TelegramLinkRequest: Encodable {
    let id: Int
    let firstName: String
    let username: String?
    let authDate: Int
    let hash: String
}

// MARK: - Auth Responses

struct AuthResponse: Decodable {
    let token: String
    let user: UserProfile
}

// MARK: - User Profile

struct UserProfile: Decodable, Equatable {
    let id: String
    let displayName: String?
    let email: String?
    let appleUserId: String?
    let telegramId: Int?
    let telegramUsername: String?
    let createdAt: String?

    var hasTelegramLinked: Bool {
        telegramId != nil
    }

    var hasAppleLinked: Bool {
        appleUserId != nil
    }

    var resolvedDisplayName: String {
        if let displayName, !displayName.isEmpty { return displayName }
        if let email, !email.isEmpty { return email }
        if let telegramUsername, !telegramUsername.isEmpty { return "@\(telegramUsername)" }
        return "User"
    }
}
