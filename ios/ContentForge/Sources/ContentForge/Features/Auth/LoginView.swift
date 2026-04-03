import SwiftUI

// MARK: - LoginView

/// Welcome screen that gates access to the main app.
/// Provides Apple Sign In and a developer bypass for testing.
struct LoginView: View {
    @Environment(AppState.self) private var appState

    @State private var isSigningIn = false
    @State private var errorMessage: String?
    @State private var showDevLogin = false
    @State private var devApiKey = ""

    private let appleSignInService = AppleSignInService()

    var body: some View {
        ZStack {
            Color.appBackground
                .ignoresSafeArea()

            VStack(spacing: 0) {
                Spacer()
                branding
                Spacer()
                signInControls
                    .padding(.bottom, Spacing.xxl)
            }
            .padding(.horizontal, Spacing.xl)
        }
        .alert("Developer Login", isPresented: $showDevLogin) {
            TextField("API Key or JWT", text: $devApiKey)
                .textInputAutocapitalization(.never)
                .autocorrectionDisabled()
            Button("Sign In") { devSignIn() }
            Button("Cancel", role: .cancel) { }
        } message: {
            Text("Enter a valid API key or JWT token to continue.")
        }
    }

    // MARK: - Branding

    private var branding: some View {
        VStack(spacing: Spacing.lg) {
            // App icon
            ZStack {
                Circle()
                    .fill(
                        LinearGradient(
                            colors: [.accentCyan.opacity(0.2), .accentPurple.opacity(0.2)],
                            startPoint: .topLeading,
                            endPoint: .bottomTrailing
                        )
                    )
                    .frame(width: 120, height: 120)

                Image(systemName: "hammer.fill")
                    .font(.system(size: 48))
                    .foregroundStyle(LinearGradient.neonGradient)
            }
            .neonGlow(.accentCyan, radius: 20)

            VStack(spacing: Spacing.xs) {
                Text("ContentForge")
                    .font(.largeTitle)
                    .fontWeight(.bold)
                    .foregroundStyle(Color.textPrimary)

                Text("Transform any content into insights")
                    .font(.body)
                    .foregroundStyle(Color.textSecondary)
                    .multilineTextAlignment(.center)
            }
        }
    }

    // MARK: - Sign In Controls

    private var signInControls: some View {
        VStack(spacing: Spacing.md) {
            if let errorMessage {
                Text(errorMessage)
                    .font(.caption)
                    .foregroundStyle(Color.accentRed)
                    .multilineTextAlignment(.center)
                    .transition(.opacity)
            }

            if isSigningIn {
                ProgressView()
                    .controlSize(.large)
                    .tint(Color.accentCyan)
                    .frame(height: 50)
            } else {
                appleSignInButton
                telegramSignInButton
                #if DEBUG
                devSignInButton
                #endif
            }

            // Dev bypass (long press on version label)
            Text("v1.0.0")
                .font(.caption2)
                .foregroundStyle(Color.textTertiary)
                .padding(.top, Spacing.sm)
                .onLongPressGesture(minimumDuration: 2) {
                    showDevLogin = true
                }
        }
    }

    private var appleSignInButton: some View {
        Button {
            Task { await performAppleSignIn() }
        } label: {
            HStack(spacing: Spacing.xs) {
                Image(systemName: "apple.logo")
                    .font(.title3)
                Text("Sign in with Apple")
                    .fontWeight(.semibold)
            }
            .frame(maxWidth: .infinity)
            .frame(height: 50)
            .foregroundStyle(Color.textPrimary)
            .background(Color.surfacePrimary)
            .clipShape(RoundedRectangle(cornerRadius: Radius.md))
            .overlay(
                RoundedRectangle(cornerRadius: Radius.md)
                    .stroke(Color.borderColor, lineWidth: 1)
            )
        }
        .disabled(isSigningIn)
    }

    #if DEBUG
    private var devSignInButton: some View {
        Button {
            AuthService.shared.apiKey = "dev-debug-token"
            AuthService.shared.currentUser = UserProfile(
                id: "dev", displayName: "Developer", email: nil,
                appleUserId: nil, telegramId: nil, telegramUsername: nil, createdAt: nil
            )
        } label: {
            HStack(spacing: Spacing.xs) {
                Image(systemName: "ladybug.fill")
                    .font(.title3)
                Text("Dev Sign In")
                    .fontWeight(.semibold)
            }
            .frame(maxWidth: .infinity)
            .frame(height: 50)
            .foregroundStyle(Color.accentCyan)
            .background(Color.surfacePrimary)
            .clipShape(RoundedRectangle(cornerRadius: Radius.md))
            .overlay(
                RoundedRectangle(cornerRadius: Radius.md)
                    .stroke(Color.accentCyan.opacity(0.5), lineWidth: 1)
            )
        }
    }
    #endif

    private var telegramSignInButton: some View {
        Button {
            if let url = URL(string: "tg://resolve?domain=ContentForgeBot") {
                UIApplication.shared.open(url)
            }
        } label: {
            HStack(spacing: Spacing.xs) {
                Image(systemName: "paperplane.fill")
                    .font(.title3)
                Text("Sign in with Telegram")
                    .fontWeight(.semibold)
            }
            .frame(maxWidth: .infinity)
            .frame(height: 50)
            .foregroundStyle(Color.textPrimary)
            .background(Color.surfacePrimary)
            .clipShape(RoundedRectangle(cornerRadius: Radius.md))
            .overlay(
                RoundedRectangle(cornerRadius: Radius.md)
                    .stroke(Color.borderColor, lineWidth: 1)
            )
        }
        .disabled(isSigningIn)
    }

    // MARK: - Actions

    @MainActor
    private func performAppleSignIn() async {
        isSigningIn = true
        errorMessage = nil

        do {
            let credential = try await appleSignInService.signIn()
            try await AuthService.shared.signInWithApple(
                identityToken: credential.identityToken,
                displayName: credential.fullName
            )
        } catch let error as AppleSignInService.AppleSignInError {
            switch error {
            case .cancelled:
                // User cancelled -- no error message needed
                break
            default:
                errorMessage = error.localizedDescription
            }
        } catch {
            errorMessage = error.localizedDescription
        }

        isSigningIn = false
    }

    private func devSignIn() {
        let trimmed = devApiKey.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !trimmed.isEmpty else { return }
        AuthService.shared.apiKey = trimmed
        // Attempt to fetch user profile in the background
        Task {
            try? await AuthService.shared.fetchCurrentUser()
        }
    }
}
