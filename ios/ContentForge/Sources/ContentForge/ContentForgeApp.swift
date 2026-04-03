import SwiftUI

@main
struct ContentForgeApp: App {

    @State private var appState = AppState.shared
    @State private var authService = AuthService.shared
    @State private var isRestoringSession = true

    var body: some Scene {
        WindowGroup {
            Group {
                if isRestoringSession {
                    launchScreen
                } else if authService.isAuthenticated {
                    mainTabView
                } else {
                    LoginView()
                        .environment(appState)
                }
            }
            .animation(.easeInOut(duration: 0.3), value: authService.isAuthenticated)
            .animation(.easeInOut(duration: 0.3), value: isRestoringSession)
            .task { await restoreSession() }
        }
    }

    // MARK: - Launch Screen

    private var launchScreen: some View {
        ZStack {
            Color.appBackground
                .ignoresSafeArea()
            VStack(spacing: Spacing.md) {
                Image(systemName: "hammer.fill")
                    .font(.system(size: 40))
                    .foregroundStyle(LinearGradient.neonGradient)
                ProgressView()
                    .tint(Color.accentCyan)
            }
        }
    }

    // MARK: - Main Tab View

    private var mainTabView: some View {
        TabView(selection: $appState.selectedTab) {
            NavigationStack {
                ContentLibraryView()
            }
            .tabItem {
                Label("Library", systemImage: "books.vertical")
            }
            .tag(AppState.Tab.library)

            NavigationStack {
                JobsListView()
            }
            .tabItem {
                Label("Jobs", systemImage: "bolt.fill")
            }
            .tag(AppState.Tab.jobs)
            .badge(appState.activeJobIds.count)

            NavigationStack {
                BundlesListView()
            }
            .tabItem {
                Label("Bundles", systemImage: "archivebox.fill")
            }
            .tag(AppState.Tab.bundles)
            .badge(appState.bundleBuilderItemIds.count)
        }
        .tint(Color.accentCyan)
        .environment(appState)
        .preferredColorScheme(appState.preferredColorScheme)
        .sheet(isPresented: $appState.isSettingsPresented) {
            SettingsView()
                .environment(appState)
        }
        .overlay(alignment: .top) {
            toastOverlay
        }
    }

    // MARK: - Toast Overlay

    @ViewBuilder
    private var toastOverlay: some View {
        if let message = appState.toastMessage {
            let borderColor = appState.toastIsError ? Color.accentRed : Color.accentGreen
            Text(message)
                .font(.subheadline)
                .fontWeight(.medium)
                .foregroundStyle(Color.textPrimary)
                .padding(.horizontal, Spacing.md)
                .padding(.vertical, Spacing.xs)
                .background(Color.surfacePrimary.opacity(0.95))
                .clipShape(Capsule())
                .overlay(Capsule().stroke(borderColor, lineWidth: 1))
                .shadow(color: borderColor.opacity(0.3), radius: 8)
                .padding(.top, Spacing.xs)
                .transition(.move(edge: .top).combined(with: .opacity))
                .animation(.spring, value: appState.toastMessage)
        }
    }

    // MARK: - Session Restoration

    @MainActor
    private func restoreSession() async {
        await authService.restoreSession()
        isRestoringSession = false
    }
}
