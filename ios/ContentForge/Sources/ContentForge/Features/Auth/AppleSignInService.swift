import AuthenticationServices
import Foundation

// MARK: - AppleSignInService

/// Coordinates the Apple Sign In flow using ASAuthorizationController.
/// Bridges the delegate-based API to async/await.
@MainActor
final class AppleSignInService: NSObject {

    // MARK: - Types

    struct AppleCredential {
        let identityToken: String
        let fullName: String?
        let email: String?
        let userIdentifier: String
    }

    enum AppleSignInError: LocalizedError {
        case missingIdentityToken
        case invalidIdentityToken
        case cancelled
        case failed(Error)

        var errorDescription: String? {
            switch self {
            case .missingIdentityToken:
                "Apple did not return an identity token."
            case .invalidIdentityToken:
                "The identity token could not be read."
            case .cancelled:
                "Sign in was cancelled."
            case .failed(let error):
                "Sign in failed: \(error.localizedDescription)"
            }
        }
    }

    // MARK: - Private State

    private var continuation: CheckedContinuation<AppleCredential, Error>?

    // MARK: - Public API

    /// Presents the Apple Sign In sheet and returns the credential on success.
    func signIn() async throws -> AppleCredential {
        try await withCheckedThrowingContinuation { continuation in
            self.continuation = continuation

            let provider = ASAuthorizationAppleIDProvider()
            let request = provider.createRequest()
            request.requestedScopes = [.fullName, .email]

            let controller = ASAuthorizationController(authorizationRequests: [request])
            controller.delegate = self
            controller.presentationContextProvider = self
            controller.performRequests()
        }
    }
}

// MARK: - ASAuthorizationControllerDelegate

extension AppleSignInService: ASAuthorizationControllerDelegate {

    nonisolated func authorizationController(
        controller: ASAuthorizationController,
        didCompleteWithAuthorization authorization: ASAuthorization
    ) {
        Task { @MainActor in
            guard let credential = authorization.credential as? ASAuthorizationAppleIDCredential else {
                continuation?.resume(throwing: AppleSignInError.missingIdentityToken)
                continuation = nil
                return
            }

            guard let tokenData = credential.identityToken else {
                continuation?.resume(throwing: AppleSignInError.missingIdentityToken)
                continuation = nil
                return
            }

            guard let identityToken = String(data: tokenData, encoding: .utf8) else {
                continuation?.resume(throwing: AppleSignInError.invalidIdentityToken)
                continuation = nil
                return
            }

            // Apple only provides the full name on the first sign-in.
            // Concatenate given + family name if available.
            var fullName: String?
            if let nameComponents = credential.fullName {
                let parts = [nameComponents.givenName, nameComponents.familyName]
                    .compactMap { $0 }
                if !parts.isEmpty {
                    fullName = parts.joined(separator: " ")
                }
            }

            let result = AppleCredential(
                identityToken: identityToken,
                fullName: fullName,
                email: credential.email,
                userIdentifier: credential.user
            )

            continuation?.resume(returning: result)
            continuation = nil
        }
    }

    nonisolated func authorizationController(
        controller: ASAuthorizationController,
        didCompleteWithError error: Error
    ) {
        Task { @MainActor in
            if let asError = error as? ASAuthorizationError, asError.code == .canceled {
                continuation?.resume(throwing: AppleSignInError.cancelled)
            } else {
                continuation?.resume(throwing: AppleSignInError.failed(error))
            }
            continuation = nil
        }
    }
}

// MARK: - ASAuthorizationControllerPresentationContextProviding

extension AppleSignInService: ASAuthorizationControllerPresentationContextProviding {

    nonisolated func presentationAnchor(for controller: ASAuthorizationController) -> ASPresentationAnchor {
        // presentationAnchor is called on the main thread by the framework.
        // Use MainActor.assumeIsolated to satisfy the compiler's concurrency checks.
        MainActor.assumeIsolated {
            guard let scene = UIApplication.shared.connectedScenes.first as? UIWindowScene,
                  let window = scene.windows.first
            else {
                return UIWindow()
            }
            return window
        }
    }
}
