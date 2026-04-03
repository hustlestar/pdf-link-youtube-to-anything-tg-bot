import Foundation
import Security

// MARK: - AuthService

/// Manages JWT-based authentication with secure Keychain storage.
/// Supports Apple Sign In and Telegram account linking.
@Observable
final class AuthService {

    // MARK: - Singleton

    static let shared = AuthService()

    private init() {
        _token = Self.loadFromKeychain(key: Self.tokenKeychainKey)
        // Migrate legacy API key if present
        if _token == nil, let legacyKey = Self.loadFromKeychain(key: Self.legacyApiKeyKeychainKey) {
            _token = legacyKey
            Self.saveToKeychain(key: Self.tokenKeychainKey, value: legacyKey)
            Self.deleteFromKeychain(key: Self.legacyApiKeyKeychainKey)
        }
    }

    // MARK: - Constants

    private static let tokenKeychainKey = "contentforge_jwt_token"
    private static let legacyApiKeyKeychainKey = "contentforge_api_key"

    // MARK: - Properties

    private var _token: String?
    var currentUser: UserProfile?

    /// The JWT token (or legacy API key) used for authorization.
    /// Setting this persists to Keychain; setting nil clears it.
    var apiKey: String? {
        get { _token }
        set {
            _token = newValue
            if let newValue {
                Self.saveToKeychain(key: Self.tokenKeychainKey, value: newValue)
            } else {
                Self.deleteFromKeychain(key: Self.tokenKeychainKey)
            }
        }
    }

    var isAuthenticated: Bool {
        guard let _token else { return false }
        return !_token.isEmpty
    }

    // MARK: - Auth Methods

    /// Authenticate with Apple Sign In.
    /// Sends the identity token JWT to the backend and stores the returned session token.
    @MainActor
    func signInWithApple(identityToken: String, displayName: String?) async throws {
        let request = AppleSignInRequest(identityToken: identityToken, displayName: displayName)
        let response: AuthResponse = try await APIClient.shared.post(APIPath.authApple, body: request)
        apiKey = response.token
        currentUser = response.user
    }

    /// Fetch the current user profile from the backend.
    @MainActor
    func fetchCurrentUser() async throws {
        let user: UserProfile = try await APIClient.shared.get(APIPath.authMe)
        currentUser = user
    }

    /// Link a Telegram account to the currently authenticated user.
    @MainActor
    func linkTelegram(_ request: TelegramLinkRequest) async throws {
        let user: UserProfile = try await APIClient.shared.post(APIPath.authLinkTelegram, body: request)
        currentUser = user
    }

    /// Sign out and clear all stored credentials.
    @MainActor
    func signOut() {
        apiKey = nil
        currentUser = nil
    }

    /// Attempt to restore the session by fetching the current user.
    /// Silently fails if the token is invalid/expired.
    @MainActor
    func restoreSession() async {
        guard isAuthenticated else { return }
        #if DEBUG
        if _token == "dev-debug-token" {
            currentUser = UserProfile(
                id: "dev", displayName: "Developer", email: nil,
                appleUserId: nil, telegramId: nil, telegramUsername: nil, createdAt: nil
            )
            return
        }
        #endif
        do {
            try await fetchCurrentUser()
        } catch {
            // Token is invalid/expired -- clear it
            signOut()
        }
    }

    // MARK: - Keychain Operations

    private static func saveToKeychain(key: String, value: String) {
        guard let data = value.data(using: .utf8) else { return }
        let query: [String: Any] = [
            kSecClass as String: kSecClassGenericPassword,
            kSecAttrAccount as String: key,
            kSecValueData as String: data
        ]
        SecItemDelete(query as CFDictionary)
        SecItemAdd(query as CFDictionary, nil)
    }

    private static func loadFromKeychain(key: String) -> String? {
        let query: [String: Any] = [
            kSecClass as String: kSecClassGenericPassword,
            kSecAttrAccount as String: key,
            kSecReturnData as String: true,
            kSecMatchLimit as String: kSecMatchLimitOne
        ]
        var result: AnyObject?
        let status = SecItemCopyMatching(query as CFDictionary, &result)
        guard status == errSecSuccess, let data = result as? Data else { return nil }
        return String(data: data, encoding: .utf8)
    }

    private static func deleteFromKeychain(key: String) {
        let query: [String: Any] = [
            kSecClass as String: kSecClassGenericPassword,
            kSecAttrAccount as String: key
        ]
        SecItemDelete(query as CFDictionary)
    }
}
