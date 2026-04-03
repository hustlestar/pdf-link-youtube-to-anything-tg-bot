import SwiftUI

// MARK: - BundlesListView

/// Lists all content bundles with pagination, swipe-to-delete, and bundle creation.
struct BundlesListView: View {

    @Environment(AppState.self) private var appState

    // MARK: - State

    @State private var bundles: [ContentBundle] = []
    @State private var currentPage = 1
    @State private var totalItems = 0
    @State private var isLoading = false
    @State private var error: String?
    @State private var bundleToDelete: ContentBundle?
    @State private var bundleName = ""
    @State private var stagedItems: [ContentItem] = []

    // MARK: - Constants

    private let pageSize = 20

    // MARK: - Computed

    private var totalPages: Int {
        max(1, (totalItems + pageSize - 1) / pageSize)
    }

    private var canCreateBundle: Bool {
        !appState.bundleBuilderItemIds.isEmpty
    }

    // MARK: - Body

    var body: some View {
        ZStack {
            Color.appBackground.ignoresSafeArea()

            Group {
                if isLoading && bundles.isEmpty && appState.bundleBuilderItemIds.isEmpty {
                    ProgressView("Loading...")
                        .tint(Color.accentCyan)
                        .foregroundStyle(Color.textSecondary)
                } else if let error, bundles.isEmpty, appState.bundleBuilderItemIds.isEmpty {
                    errorState(error)
                } else if bundles.isEmpty && appState.bundleBuilderItemIds.isEmpty {
                    emptyState
                } else {
                    bundlesList
                }
            }
        }
        .navigationTitle("Bundles")
        .navigationDestination(for: ContentBundle.self) { bundle in
            BundleDetailView(bundleId: bundle.id)
        }
        .toolbar {
            ToolbarItem(placement: .navigationBarLeading) {
                Button {
                    appState.isSettingsPresented = true
                } label: {
                    Image(systemName: "gearshape.fill")
                        .foregroundStyle(Color.textSecondary)
                }
            }
            ToolbarItem(placement: .primaryAction) {
                if canCreateBundle {
                    createBundleButton
                }
            }
        }
        .alert("Delete Bundle", isPresented: showDeleteAlert, presenting: bundleToDelete) { bundle in
            Button("Delete", role: .destructive) {
                Task { await deleteBundle(bundle) }
            }
            Button("Cancel", role: .cancel) {}
        } message: { bundle in
            let name = bundle.name ?? "Unnamed Bundle"
            Text("Are you sure you want to delete \"\(name)\"? This action cannot be undone.")
        }
        .task {
            await loadBundles()
            await loadStagedItems()
        }
        .onChange(of: appState.bundleBuilderItemIds) {
            Task { await loadStagedItems() }
        }
    }

    // MARK: - Computed Binding

    private var showDeleteAlert: Binding<Bool> {
        Binding(
            get: { bundleToDelete != nil },
            set: { if !$0 { bundleToDelete = nil } }
        )
    }

    // MARK: - Subviews

    private func errorState(_ message: String) -> some View {
        EmptyStateView(
            systemImage: "exclamationmark.triangle",
            title: "Error",
            message: message,
            actionTitle: "Retry"
        ) {
            Task { await loadBundles() }
        }
    }

    private var emptyState: some View {
        EmptyStateView(
            systemImage: "archivebox",
            title: "No Bundles Yet",
            message: "Create a bundle by selecting content items from the Library"
        )
    }

    private var bundlesList: some View {
        List {
            if !appState.bundleBuilderItemIds.isEmpty {
                Section {
                    TextField("Bundle name (optional)", text: $bundleName)
                        .font(.subheadline)
                        .foregroundStyle(Color.textPrimary)
                        .listRowBackground(Color.surfacePrimary)

                    ForEach(stagedItems) { item in
                        HStack(spacing: Spacing.xs) {
                            SourceTypeIcon(sourceType: item.sourceType, size: 20)
                            Text(item.title)
                                .font(.footnote)
                                .foregroundStyle(Color.textPrimary)
                                .lineLimit(1)
                            Spacer()
                            Button {
                                appState.bundleBuilderItemIds.removeAll { $0 == item.id }
                                stagedItems.removeAll { $0.id == item.id }
                            } label: {
                                Image(systemName: "minus.circle.fill")
                                    .foregroundStyle(Color.accentRed)
                            }
                            .buttonStyle(.plain)
                        }
                        .listRowBackground(Color.accentCyan.opacity(0.05))
                    }

                    HStack {
                        Button("Clear") {
                            appState.bundleBuilderItemIds.removeAll()
                            stagedItems.removeAll()
                            bundleName = ""
                        }
                        .font(.subheadline)
                        .foregroundStyle(Color.accentRed)

                        Spacer()

                        Text("\(appState.bundleBuilderItemIds.count) items")
                            .font(.caption)
                            .foregroundStyle(Color.textTertiary)

                        Button("Create") {
                            Task { await createBundle() }
                        }
                        .buttonStyle(.neon)
                    }
                    .listRowBackground(Color.surfacePrimary)
                } header: {
                    DarkSectionHeader(title: "New Bundle")
                }
            }

            Section {
                ForEach(bundles) { bundle in
                    NavigationLink(value: bundle) {
                        bundleRow(bundle)
                    }
                    .listRowBackground(Color.surfacePrimary)
                    .swipeActions(edge: .trailing, allowsFullSwipe: false) {
                        Button(role: .destructive) {
                            bundleToDelete = bundle
                        } label: {
                            Label("Delete", systemImage: "trash")
                        }
                    }
                }

                if totalItems > pageSize {
                    paginationSection
                }
            } header: {
                if !appState.bundleBuilderItemIds.isEmpty {
                    DarkSectionHeader(title: "History")
                }
            }
        }
        .listStyle(.insetGrouped)
        .scrollContentBackground(.hidden)
        .background(Color.appBackground)
        .refreshable { await loadBundles() }
    }

    private func bundleRow(_ bundle: ContentBundle) -> some View {
        VStack(alignment: .leading, spacing: Spacing.xs) {
            let displayName = bundle.name ?? "Unnamed Bundle"
            Text(displayName)
                .font(.headline)
                .foregroundStyle(Color.textPrimary)
                .lineLimit(1)

            HStack(spacing: Spacing.sm) {
                let itemCount = bundle.contentIds.count
                Label("\(itemCount) item\(itemCount == 1 ? "" : "s")", systemImage: "doc.on.doc")
                    .font(.caption)
                    .foregroundStyle(Color.textSecondary)

                Text(bundle.createdAt.formattedRelative)
                    .font(.caption)
                    .foregroundStyle(Color.textTertiary)
            }
        }
        .padding(.vertical, Spacing.xxs)
    }

    private var paginationSection: some View {
        Section {
            HStack {
                Button("Previous") {
                    currentPage -= 1
                    Task { await loadBundles() }
                }
                .foregroundStyle(Color.accentCyan)
                .disabled(currentPage <= 1)

                Spacer()

                Text("Page \(currentPage) of \(totalPages)")
                    .font(.caption)
                    .foregroundStyle(Color.textSecondary)

                Spacer()

                Button("Next") {
                    currentPage += 1
                    Task { await loadBundles() }
                }
                .foregroundStyle(Color.accentCyan)
                .disabled(currentPage >= totalPages)
            }
            .listRowBackground(Color.surfacePrimary)
        }
    }

    private var createBundleButton: some View {
        Button {
            Task { await createBundle() }
        } label: {
            Label("Create Bundle", systemImage: "plus.rectangle.on.folder")
                .foregroundStyle(Color.accentCyan)
        }
    }

    // MARK: - Actions

    @MainActor
    private func loadBundles() async {
        isLoading = true
        error = nil
        do {
            let response = try await BundleService.shared.listBundles(
                page: currentPage,
                pageSize: pageSize
            )
            bundles = response.items
            totalItems = response.total
        } catch {
            self.error = error.localizedDescription
        }
        isLoading = false
    }

    @MainActor
    private func deleteBundle(_ bundle: ContentBundle) async {
        do {
            try await BundleService.shared.deleteBundle(id: bundle.id)
            bundles.removeAll { $0.id == bundle.id }
            totalItems = max(0, totalItems - 1)
            appState.showToast("Bundle deleted")
        } catch {
            appState.showToast("Failed to delete: \(error.localizedDescription)", isError: true)
        }
    }

    @MainActor
    private func createBundle() async {
        let itemIds = appState.bundleBuilderItemIds
        guard !itemIds.isEmpty else { return }
        do {
            var request = BundleCreate(contentIds: itemIds)
            let trimmed = bundleName.trimmingCharacters(in: .whitespacesAndNewlines)
            if !trimmed.isEmpty { request.name = trimmed }
            let created = try await BundleService.shared.createBundle(request)
            appState.bundleBuilderItemIds.removeAll()
            stagedItems.removeAll()
            bundleName = ""
            bundles.insert(created, at: 0)
            totalItems += 1
            appState.showToast("Bundle created")
        } catch {
            appState.showToast("Failed to create bundle: \(error.localizedDescription)", isError: true)
        }
    }

    @MainActor
    private func loadStagedItems() async {
        var loaded: [ContentItem] = []
        for id in appState.bundleBuilderItemIds {
            do {
                let item = try await ContentService.shared.getContent(id: id)
                loaded.append(item)
            } catch {
                // Item may have been deleted; skip
            }
        }
        stagedItems = loaded
    }
}
