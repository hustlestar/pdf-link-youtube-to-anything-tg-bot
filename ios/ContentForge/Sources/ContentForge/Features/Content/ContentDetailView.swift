import SwiftUI

// MARK: - ContentDetailView

/// Full content detail view with extracted text, metadata, language switching, and recent jobs.
struct ContentDetailView: View {

    let contentId: String

    @Environment(AppState.self) private var appState

    // MARK: - State

    @State private var content: ContentItem?
    @State private var extractedText: String?
    @State private var selectedLanguage: String?
    @State private var isLoading = true
    @State private var error: String?
    @State private var showProcessingSheet = false
    @State private var selectedTab = 0
    @State private var recentJobs: [Job] = []

    // MARK: - Body

    var body: some View {
        Group {
            if isLoading {
                ProgressView("Loading...")
                    .tint(Color.accentCyan)
                    .foregroundStyle(Color.textSecondary)
            } else if let error {
                EmptyStateView(
                    systemImage: "exclamationmark.triangle",
                    title: "Error",
                    message: error,
                    actionTitle: "Retry"
                ) {
                    Task { await loadContent() }
                }
            } else if let content {
                scrollContent(content)
            }
        }
        .background(Color.appBackground)
        .navigationTitle(content?.title ?? "Content")
        .navigationBarTitleDisplayMode(.inline)
        .sheet(isPresented: $showProcessingSheet) {
            if let content {
                ProcessingSheet(contentId: content.id)
            }
        }
        .task { await loadContent() }
    }

    // MARK: - Main Scroll Content

    private func scrollContent(_ content: ContentItem) -> some View {
        ScrollView {
            VStack(alignment: .leading, spacing: Spacing.md) {
                headerCard(content)
                actionButtons(content)

                if !recentJobs.isEmpty {
                    recentJobsSection
                }

                tabPicker
                tabContent(content)
            }
            .padding(.vertical)
        }
        .background(Color.appBackground)
    }

    // MARK: - Header Card

    private func headerCard(_ content: ContentItem) -> some View {
        VStack(alignment: .leading, spacing: Spacing.sm) {
            headerTopRow(content)
            headerMetaRow(content)
            headerTagsRow(content)
            languageSwitcher(content)
        }
        .padding(Spacing.md)
        .glassCard(cornerRadius: Radius.md)
        .padding(.horizontal)
    }

    private func headerTopRow(_ content: ContentItem) -> some View {
        HStack {
            SourceTypeIcon(sourceType: content.sourceType, size: 40)
            VStack(alignment: .leading) {
                Text(content.title)
                    .font(.title3)
                    .fontWeight(.semibold)
                    .foregroundStyle(Color.textPrimary)
                if let url = content.sourceUrl {
                    Link(url, destination: URL(string: url) ?? URL(string: "about:blank")!)
                        .font(.caption)
                        .foregroundStyle(Color.accentCyan)
                        .lineLimit(1)
                }
            }
            Spacer()
            StatusBadge(status: content.processingStatus)
        }
    }

    private func headerMetaRow(_ content: ContentItem) -> some View {
        HStack(spacing: Spacing.sm) {
            if content.charCount > 0 {
                Label("\(content.charCount.formatted()) chars", systemImage: "character.cursor.ibeam")
                    .font(.caption)
                    .foregroundStyle(Color.textSecondary)
            }
            if let lang = content.detectedLanguage {
                LanguageBadge(language: lang)
            }
            Text(content.createdAt.formattedRelative)
                .font(.caption)
                .foregroundStyle(Color.textTertiary)
        }
    }

    @ViewBuilder
    private func headerTagsRow(_ content: ContentItem) -> some View {
        if !content.tags.isEmpty {
            ScrollView(.horizontal, showsIndicators: false) {
                HStack(spacing: Spacing.xs) {
                    ForEach(content.tags, id: \.self) { tag in
                        TagBadge(name: tag)
                    }
                }
            }
        }
    }

    @ViewBuilder
    private func languageSwitcher(_ content: ContentItem) -> some View {
        if let paths = content.extractedTextPaths, paths.count > 1 {
            HStack {
                Text("Language:")
                    .font(.caption)
                    .foregroundStyle(Color.textSecondary)
                ForEach(Array(paths.keys.sorted()), id: \.self) { lang in
                    Button(lang.uppercased()) {
                        selectedLanguage = lang
                        Task { await loadText() }
                    }
                    .font(.caption)
                    .fontWeight(.medium)
                    .padding(.horizontal, Spacing.xs)
                    .padding(.vertical, Spacing.xxs)
                    .background(selectedLanguage == lang ? Color.accentCyan.opacity(0.2) : Color.surfaceSecondary)
                    .foregroundStyle(selectedLanguage == lang ? Color.accentCyan : Color.textSecondary)
                    .clipShape(RoundedRectangle(cornerRadius: Radius.sm))
                }
            }
        }
    }

    // MARK: - Action Buttons

    private func actionButtons(_ content: ContentItem) -> some View {
        HStack(spacing: Spacing.sm) {
            Button {
                showProcessingSheet = true
            } label: {
                Label("Process with AI", systemImage: "sparkles")
            }
            .buttonStyle(.neon)

            if content.sourceUrl != nil {
                Button {
                    Task { await reextract(content) }
                } label: {
                    Label("Re-extract", systemImage: "arrow.clockwise")
                        .fontWeight(.medium)
                        .foregroundStyle(Color.accentCyan)
                }
                .padding(.horizontal, Spacing.md)
                .padding(.vertical, Spacing.xs)
                .background(Color.accentCyan.opacity(0.1))
                .clipShape(RoundedRectangle(cornerRadius: Radius.md))
                .overlay(
                    RoundedRectangle(cornerRadius: Radius.md)
                        .stroke(Color.accentCyan.opacity(0.3), lineWidth: 1)
                )
            }
        }
        .padding(.horizontal)
    }

    // MARK: - Recent Jobs

    private var recentJobsSection: some View {
        VStack(alignment: .leading, spacing: Spacing.xs) {
            Text("Recent Jobs")
                .font(.headline)
                .foregroundStyle(Color.textPrimary)
                .padding(.horizontal)

            ForEach(recentJobs) { job in
                HStack {
                    StatusBadge(status: job.status)
                    Text(
                        job.processingType
                            .replacingOccurrences(of: "_", with: " ")
                            .capitalized
                    )
                    .font(.subheadline)
                    .foregroundStyle(Color.textPrimary)
                    Spacer()
                    Text(job.createdAt.formattedRelative)
                        .font(.caption)
                        .foregroundStyle(Color.textTertiary)
                }
                .padding(.horizontal)
                .padding(.vertical, Spacing.xs)
            }
        }
    }

    // MARK: - Tab Content

    private var tabPicker: some View {
        Picker("View", selection: $selectedTab) {
            Text("Text").tag(0)
            Text("Metadata").tag(1)
        }
        .pickerStyle(.segmented)
        .padding(.horizontal)
    }

    @ViewBuilder
    private func tabContent(_ content: ContentItem) -> some View {
        if selectedTab == 0 {
            textSection
        } else {
            metadataSection(content)
        }
    }

    @ViewBuilder
    private var textSection: some View {
        if let text = extractedText {
            TextViewer(text: text)
                .padding(.horizontal)
        } else {
            ProgressView("Loading text...")
                .tint(Color.accentCyan)
                .foregroundStyle(Color.textSecondary)
                .padding(Spacing.md)
        }
    }

    private func metadataSection(_ content: ContentItem) -> some View {
        VStack(alignment: .leading, spacing: Spacing.xs) {
            ForEach(Array(content.metadata.keys.sorted()), id: \.self) { key in
                HStack(alignment: .top) {
                    Text(key)
                        .font(.caption)
                        .fontWeight(.semibold)
                        .foregroundStyle(Color.textSecondary)
                        .frame(width: 100, alignment: .trailing)
                    Text(metadataDisplayValue(content.metadata[key]))
                        .font(.caption)
                        .foregroundStyle(Color.textPrimary)
                        .textSelection(.enabled)
                }
            }
        }
        .padding(Spacing.md)
    }

    // MARK: - Data Loading

    @MainActor
    private func loadContent() async {
        isLoading = true
        error = nil
        do {
            async let contentTask = ContentService.shared.getContent(id: contentId)
            async let jobsTask = JobService.shared.listJobs(pageSize: 5, contentId: contentId)

            content = try await contentTask
            let jobsResponse = try await jobsTask
            recentJobs = jobsResponse.items

            await loadText()
            isLoading = false
        } catch {
            self.error = error.localizedDescription
            isLoading = false
        }
    }

    @MainActor
    private func loadText() async {
        do {
            let contentWithText = try await ContentService.shared.getContentWithText(
                id: contentId,
                language: selectedLanguage
            )
            extractedText = contentWithText.extractedText
        } catch {
            // Text loading is secondary; don't block the view
        }
    }

    @MainActor
    private func reextract(_ content: ContentItem) async {
        guard let url = content.sourceUrl else { return }
        do {
            let request = ContentCreateFromURL(
                url: url,
                sourceType: content.sourceType,
                forceReprocess: true,
                targetLanguage: selectedLanguage
            )
            let updated = try await ContentService.shared.createFromURL(request)
            self.content = updated
            await loadText()
            appState.showToast("Content re-extracted")
        } catch {
            appState.showToast("Re-extraction failed: \(error.localizedDescription)", isError: true)
        }
    }

    // MARK: - Helpers

    private func metadataDisplayValue(_ value: AnyCodable?) -> String {
        guard let value else { return "null" }
        if value.isNull { return "null" }
        if let string = value.stringValue { return string }
        if let int = value.intValue { return String(int) }
        if let double = value.doubleValue { return String(double) }
        if let bool = value.boolValue { return String(bool) }
        return String(describing: value.value)
    }
}
