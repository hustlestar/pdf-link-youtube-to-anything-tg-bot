import SwiftUI

struct SettingsView: View {
    @Environment(\.dismiss) private var dismiss
    @Environment(AppState.self) private var appState

    @State private var serverURL: String = APIClient.shared.baseURL
    @State private var connectionStatus: ConnectionStatus = .unknown
    @State private var isTesting = false
    @State private var showSignOutConfirmation = false

    enum ConnectionStatus {
        case unknown, success, failed

        var color: Color {
            switch self {
            case .unknown: .textTertiary
            case .success: .accentGreen
            case .failed: .accentRed
            }
        }

        var label: String {
            switch self {
            case .unknown: "Not tested"
            case .success: "Connected"
            case .failed: "Failed"
            }
        }
    }

    var body: some View {
        NavigationStack {
            Form {
                accountSection
                themeSection
                serverSection
                connectionSection
                aboutSection
                signOutSection
            }
            .scrollContentBackground(.hidden)
            .background(Color.appBackground)
            .navigationTitle("Settings")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .confirmationAction) {
                    Button("Done") {
                        saveServerURL()
                        dismiss()
                    }
                    .foregroundStyle(Color.accentCyan)
                }
            }
            .confirmationDialog(
                "Sign Out",
                isPresented: $showSignOutConfirmation,
                titleVisibility: .visible
            ) {
                Button("Sign Out", role: .destructive) {
                    AuthService.shared.signOut()
                    dismiss()
                }
                Button("Cancel", role: .cancel) { }
            } message: {
                Text("Are you sure you want to sign out? You will need to sign in again to use the app.")
            }
        }
    }

    // MARK: - Account Section

    private var accountSection: some View {
        Section {
            if let user = AuthService.shared.currentUser {
                // Display name
                HStack {
                    Label {
                        Text(user.resolvedDisplayName)
                            .foregroundStyle(Color.textPrimary)
                    } icon: {
                        Image(systemName: "person.circle.fill")
                            .foregroundStyle(Color.accentCyan)
                    }
                    Spacer()
                }
                .listRowBackground(Color.surfacePrimary)

                // Email
                if let email = user.email, !email.isEmpty {
                    HStack {
                        Label {
                            Text(email)
                                .foregroundStyle(Color.textSecondary)
                                .font(.subheadline)
                        } icon: {
                            Image(systemName: "envelope.fill")
                                .foregroundStyle(Color.textTertiary)
                        }
                        Spacer()
                    }
                    .listRowBackground(Color.surfacePrimary)
                }

                // Apple linked
                if user.hasAppleLinked {
                    HStack {
                        Label {
                            Text("Apple Account linked")
                                .foregroundStyle(Color.textSecondary)
                                .font(.subheadline)
                        } icon: {
                            Image(systemName: "apple.logo")
                                .foregroundStyle(Color.textTertiary)
                        }
                        Spacer()
                        Image(systemName: "checkmark.circle.fill")
                            .foregroundStyle(Color.accentGreen)
                    }
                    .listRowBackground(Color.surfacePrimary)
                }

                // Telegram status
                telegramRow(for: user)
            } else {
                HStack {
                    Text("Signed in")
                        .foregroundStyle(Color.textSecondary)
                    Spacer()
                    Image(systemName: "checkmark.circle.fill")
                        .foregroundStyle(Color.accentGreen)
                }
                .listRowBackground(Color.surfacePrimary)
            }
        } header: {
            DarkSectionHeader(title: "Account")
        }
    }

    @ViewBuilder
    private func telegramRow(for user: UserProfile) -> some View {
        if user.hasTelegramLinked {
            HStack {
                Label {
                    VStack(alignment: .leading, spacing: 2) {
                        Text("Telegram linked")
                            .foregroundStyle(Color.textSecondary)
                            .font(.subheadline)
                        if let username = user.telegramUsername, !username.isEmpty {
                            Text("@\(username)")
                                .foregroundStyle(Color.textTertiary)
                                .font(.caption)
                        }
                    }
                } icon: {
                    Image(systemName: "paperplane.fill")
                        .foregroundStyle(Color.textTertiary)
                }
                Spacer()
                Image(systemName: "checkmark.circle.fill")
                    .foregroundStyle(Color.accentGreen)
            }
            .listRowBackground(Color.surfacePrimary)
        } else {
            NavigationLink {
                TelegramLinkGuideView()
                    .environment(appState)
            } label: {
                Label {
                    Text("Link Telegram Account")
                        .foregroundStyle(Color.accentCyan)
                        .font(.subheadline)
                } icon: {
                    Image(systemName: "paperplane")
                        .foregroundStyle(Color.accentCyan)
                }
            }
            .listRowBackground(Color.surfacePrimary)
        }
    }

    // MARK: - Theme Section

    private var themeSection: some View {
        Section {
            @Bindable var state = appState
            Picker("Theme", selection: $state.theme) {
                ForEach(AppTheme.allCases, id: \.self) { theme in
                    Text(theme.label).tag(theme)
                }
            }
            .foregroundStyle(Color.textPrimary)
            .listRowBackground(Color.surfacePrimary)
        } header: {
            DarkSectionHeader(title: "Appearance")
        }
    }

    // MARK: - Server Section

    private var serverSection: some View {
        Section {
            TextField("Server URL", text: $serverURL)
                .textContentType(.URL)
                .autocorrectionDisabled()
                .textInputAutocapitalization(.never)
                .foregroundStyle(Color.textPrimary)
                .onSubmit { saveServerURL() }
                .listRowBackground(Color.surfacePrimary)
        } header: {
            DarkSectionHeader(title: "Server")
        }
    }

    // MARK: - Connection Section

    private var connectionSection: some View {
        Section {
            HStack {
                Circle()
                    .fill(connectionStatus.color)
                    .frame(width: 10, height: 10)
                    .neonGlow(connectionStatus.color, radius: 4)
                Text(connectionStatus.label)
                    .font(.subheadline)
                    .foregroundStyle(Color.textPrimary)
                Spacer()
                Button {
                    saveServerURL()
                    Task { await testConnection() }
                } label: {
                    if isTesting {
                        ProgressView()
                            .controlSize(.small)
                            .tint(Color.accentCyan)
                    } else {
                        Text("Test Connection")
                            .fontWeight(.medium)
                    }
                }
                .buttonStyle(.neon)
                .disabled(isTesting)
            }
            .listRowBackground(Color.surfacePrimary)
        } header: {
            DarkSectionHeader(title: "Connection")
        }
    }

    // MARK: - About Section

    private var aboutSection: some View {
        Section {
            LabeledContent("App", value: "ContentForge")
                .foregroundStyle(Color.textPrimary)
                .listRowBackground(Color.surfacePrimary)
            LabeledContent("Version", value: "1.0.0")
                .foregroundStyle(Color.textPrimary)
                .listRowBackground(Color.surfacePrimary)
        } header: {
            DarkSectionHeader(title: "About")
        }
    }

    // MARK: - Sign Out Section

    private var signOutSection: some View {
        Section {
            Button(role: .destructive) {
                showSignOutConfirmation = true
            } label: {
                HStack {
                    Spacer()
                    Text("Sign Out")
                        .fontWeight(.medium)
                    Spacer()
                }
            }
            .listRowBackground(Color.surfacePrimary)
        }
    }

    // MARK: - Actions

    private func saveServerURL() {
        APIClient.shared.baseURL = serverURL.trimmingCharacters(in: .whitespacesAndNewlines)
    }

    @MainActor
    private func testConnection() async {
        isTesting = true
        do {
            struct HealthResponse: Codable {
                let status: String
            }
            let _: HealthResponse = try await APIClient.shared.get(APIPath.health)
            connectionStatus = .success
            appState.showToast("Connected successfully")
        } catch {
            connectionStatus = .failed
            appState.showToast("Connection failed: \(error.localizedDescription)", isError: true)
        }
        isTesting = false
    }
}

// MARK: - Telegram Link Guide View

/// Explains how to link a Telegram account by interacting with the bot.
struct TelegramLinkGuideView: View {
    @Environment(\.dismiss) private var dismiss
    @Environment(AppState.self) private var appState

    var body: some View {
        ScrollView {
            VStack(spacing: Spacing.xl) {
                // Header
                Image(systemName: "paperplane.fill")
                    .font(.system(size: 48))
                    .foregroundStyle(LinearGradient.neonGradient)
                    .padding(.top, Spacing.xxl)

                Text("Link Telegram Account")
                    .font(.title2)
                    .fontWeight(.bold)
                    .foregroundStyle(Color.textPrimary)

                Text("Connect your Telegram account to sync content between the bot and this app.")
                    .font(.body)
                    .foregroundStyle(Color.textSecondary)
                    .multilineTextAlignment(.center)
                    .padding(.horizontal, Spacing.xl)

                // Steps
                VStack(alignment: .leading, spacing: Spacing.lg) {
                    stepRow(number: 1, text: "Open Telegram and find the ContentForge bot")
                    stepRow(number: 2, text: "Send the /link command to the bot")
                    stepRow(number: 3, text: "The bot will confirm the account is linked")
                }
                .padding(Spacing.lg)
                .glassCard()
                .padding(.horizontal, Spacing.md)

                // Open Telegram button
                Button {
                    openTelegram()
                } label: {
                    HStack(spacing: Spacing.xs) {
                        Image(systemName: "arrow.up.right.square")
                        Text("Open Telegram")
                    }
                    .frame(maxWidth: .infinity)
                }
                .buttonStyle(.neon)
                .padding(.horizontal, Spacing.xl)

                // Refresh status
                Button {
                    Task { await refreshUser() }
                } label: {
                    Text("I've linked my account -- refresh")
                        .font(.subheadline)
                        .foregroundStyle(Color.accentCyan)
                }
                .padding(.top, Spacing.sm)

                Spacer()
            }
        }
        .background(Color.appBackground)
        .navigationBarTitleDisplayMode(.inline)
    }

    private func stepRow(number: Int, text: String) -> some View {
        HStack(alignment: .top, spacing: Spacing.sm) {
            Text("\(number)")
                .font(.caption)
                .fontWeight(.bold)
                .foregroundStyle(.white)
                .frame(width: 24, height: 24)
                .background(LinearGradient.neonGradient)
                .clipShape(Circle())

            Text(text)
                .font(.subheadline)
                .foregroundStyle(Color.textPrimary)
        }
    }

    private func openTelegram() {
        // Deep link to the bot. Replace bot username as needed.
        if let url = URL(string: "tg://resolve?domain=ContentForgeBot") {
            UIApplication.shared.open(url)
        }
    }

    @MainActor
    private func refreshUser() async {
        do {
            try await AuthService.shared.fetchCurrentUser()
            if AuthService.shared.currentUser?.hasTelegramLinked == true {
                appState.showToast("Telegram account linked")
                dismiss()
            } else {
                appState.showToast("No Telegram link found yet. Try again after using /link in the bot.", isError: true)
            }
        } catch {
            appState.showToast("Could not refresh: \(error.localizedDescription)", isError: true)
        }
    }
}
