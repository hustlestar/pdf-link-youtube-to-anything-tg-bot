import SwiftUI

// MARK: - App Theme

enum AppTheme: String, CaseIterable {
    case auto
    case light
    case dark

    var label: String {
        switch self {
        case .auto: "Auto"
        case .light: "Light"
        case .dark: "Dark"
        }
    }
}

@Observable
final class AppState {

    // MARK: - Singleton

    static let shared = AppState()

    private static let viewedIdsKey = "contentforge.viewedContentIds"

    private init() {
        theme = AppTheme(rawValue: UserDefaults.standard.string(forKey: "appTheme") ?? "") ?? .auto
        let stored = UserDefaults.standard.stringArray(forKey: Self.viewedIdsKey) ?? []
        viewedContentIds = Set(stored)
    }

    // MARK: - Tab Navigation

    enum Tab: Int, Hashable {
        case library
        case jobs
        case bundles
    }

    var selectedTab: Tab = .library

    // MARK: - Theme

    var theme: AppTheme = .auto {
        didSet { UserDefaults.standard.set(theme.rawValue, forKey: "appTheme") }
    }

    var preferredColorScheme: ColorScheme? {
        switch theme {
        case .auto: nil
        case .light: .light
        case .dark: .dark
        }
    }

    // MARK: - Settings

    var isSettingsPresented = false

    // MARK: - Toast

    var toastMessage: String?
    var toastIsError = false

    func showToast(_ message: String, isError: Bool = false) {
        toastMessage = message
        toastIsError = isError

        Task { @MainActor in
            try? await Task.sleep(for: .seconds(3))
            toastMessage = nil
            toastIsError = false
        }
    }

    // MARK: - Projects

    var selectedProjectId: String? = nil
    var projects: [Project] = []

    // MARK: - Active Jobs

    var activeJobIds: Set<String> = []

    /// Content IDs that currently have an active AI job running.
    /// Derived from JobPollingService — updates reactively as jobs are polled.
    var activeJobContentIds: Set<String> {
        Set(
            JobPollingService.shared.polledJobs.values
                .filter { $0.isActive }
                .compactMap { $0.contentId }
        )
    }

    // MARK: - Viewed Content

    var viewedContentIds: Set<String> = []

    func markViewed(_ contentId: String) {
        viewedContentIds.insert(contentId)
        UserDefaults.standard.set(Array(viewedContentIds), forKey: Self.viewedIdsKey)
    }

    // MARK: - Bundle Builder

    var bundleBuilderItemIds: [String] = []
    var isBundleBuilderVisible = false
}
