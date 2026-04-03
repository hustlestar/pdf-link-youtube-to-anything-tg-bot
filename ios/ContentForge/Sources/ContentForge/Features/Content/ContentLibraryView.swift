import SwiftUI

// MARK: - ContentLibraryView

/// Main content library with adaptive grid, horizontal project/tag filtering, and pagination.
struct ContentLibraryView: View {

    @Environment(AppState.self) private var appState

    // MARK: - State

    @State private var items: [ContentItem] = []
    @State private var tags: [Tag] = []
    @State private var selectedTags: Set<String> = []
    @State private var currentPage = 1
    @State private var totalItems = 0
    @State private var isLoading = false
    @State private var error: String?
    @State private var showAddSheet = false
    @State private var isListView = true
    @State private var popoverItemId: String?

    // MARK: - Project Alert State

    @State private var showCreateProjectAlert = false
    @State private var showRenameProjectAlert = false
    @State private var showDeleteProjectConfirmation = false
    @State private var projectAlertName = ""
    @State private var projectToModify: Project?

    // MARK: - Constants

    private let pageSize = 20
    private let columns = [GridItem(.adaptive(minimum: 160), spacing: Spacing.sm)]

    // MARK: - Computed

    private var totalPages: Int {
        max(1, (totalItems + pageSize - 1) / pageSize)
    }

    private var filteredItems: [ContentItem] {
        guard !selectedTags.isEmpty else { return items }
        return items.filter { item in
            !selectedTags.isDisjoint(with: Set(item.tags))
        }
    }

    // MARK: - Body

    var body: some View {
        VStack(spacing: 0) {
            projectFilterBar

            ZStack {
                Color.appBackground.ignoresSafeArea()

                if isLoading && items.isEmpty {
                    ProgressView("Loading...")
                        .tint(Color.accentCyan)
                        .foregroundStyle(Color.textSecondary)
                } else if let error, items.isEmpty {
                    EmptyStateView(
                        systemImage: "exclamationmark.triangle",
                        title: "Error",
                        message: error,
                        actionTitle: "Retry"
                    ) {
                        Task { await loadContent() }
                    }
                } else if items.isEmpty && OfflineQueueService.shared.items.isEmpty {
                    EmptyStateView(
                        systemImage: "doc.text.magnifyingglass",
                        title: "No Content Yet",
                        message: "Add your first content by tapping the + button",
                        actionTitle: "Add Content"
                    ) {
                        showAddSheet = true
                    }
                } else {
                    contentScrollView
                }
            }
        }
        .background(Color.appBackground)
        .navigationTitle("My Content")
        .navigationBarTitleDisplayMode(.inline)
        .navigationDestination(for: ContentItem.self) { item in
            ContentDetailView(contentId: item.id)
        }
        .toolbar {
            ToolbarItem(placement: .navigationBarLeading) {
                HStack(spacing: Spacing.xs) {
                    Button {
                        appState.isSettingsPresented = true
                    } label: {
                        Image(systemName: "gearshape.fill")
                            .foregroundStyle(Color.textSecondary)
                    }
                    Button {
                        withAnimation { isListView.toggle() }
                    } label: {
                        Image(systemName: isListView ? "square.grid.2x2" : "list.bullet")
                            .foregroundStyle(Color.textSecondary)
                    }
                }
            }
            ToolbarItem(placement: .primaryAction) {
                Button {
                    showAddSheet = true
                } label: {
                    Image(systemName: "plus.circle.fill")
                        .foregroundStyle(Color.accentCyan)
                }
            }
        }
        .sheet(isPresented: $showAddSheet) {
            AddContentSheet {
                Task { await loadContent() }
            }
        }
        .alert("New Project", isPresented: $showCreateProjectAlert) {
            TextField("Project name", text: $projectAlertName)
            Button("Create") { Task { await createProject() } }
            Button("Cancel", role: .cancel) { projectAlertName = "" }
        }
        .alert("Rename Project", isPresented: $showRenameProjectAlert) {
            TextField("New name", text: $projectAlertName)
            Button("Rename") { Task { await renameProject() } }
            Button("Cancel", role: .cancel) {
                projectAlertName = ""
                projectToModify = nil
            }
        }
        .alert("Delete Project?", isPresented: $showDeleteProjectConfirmation) {
            Button("Delete", role: .destructive) { Task { await deleteProject() } }
            Button("Cancel", role: .cancel) { projectToModify = nil }
        } message: {
            Text("This will remove the project but not its content.")
        }
        .task { await loadInitialData() }
        .onChange(of: appState.selectedProjectId) {
            currentPage = 1
            Task { await loadContent() }
        }
    }

    // MARK: - Subviews

    private var contentScrollView: some View {
        VStack(spacing: 0) {
            tagFilterBar

            if isListView {
                contentList
            } else {
                contentGrid
            }
        }
    }

    private var contentList: some View {
        List {
            // Offline queue section
            let offlineItems = OfflineQueueService.shared.items
            if !offlineItems.isEmpty {
                Section {
                    ForEach(offlineItems) { item in
                        OfflineQueueRow(item: item)
                            .listRowInsets(EdgeInsets(top: 6, leading: 12, bottom: 6, trailing: 12))
                            .listRowBackground(Color.surfacePrimary)
                    }
                } header: {
                    DarkSectionHeader(title: "Offline Queue (\(offlineItems.count))")
                }
            }

            // Remote content
            ForEach(filteredItems) { item in
                NavigationLink(value: item) {
                    ContentRow(item: item)
                }
                .listRowInsets(EdgeInsets(top: 6, leading: 12, bottom: 6, trailing: 12))
                .listRowBackground(Color.surfacePrimary)
                .contextMenu { itemContextMenu(item) }
                .swipeActions(edge: .leading, allowsFullSwipe: true) {
                    Button {
                        guard !appState.bundleBuilderItemIds.contains(item.id) else {
                            appState.showToast("Already in bundle")
                            return
                        }
                        appState.bundleBuilderItemIds.append(item.id)
                        appState.showToast("Added to bundle")
                    } label: {
                        Label("Bundle", systemImage: "archivebox.fill")
                    }
                    .tint(Color.accentCyan)
                }
                .swipeActions(edge: .trailing, allowsFullSwipe: true) {
                    Button {
                        popoverItemId = item.id
                    } label: {
                        Label("Move", systemImage: "folder.fill")
                    }
                    .tint(Color.accentPurple)
                }
                .popover(
                    isPresented: Binding(
                        get: { popoverItemId == item.id },
                        set: { if !$0 { popoverItemId = nil } }
                    ),
                    arrowEdge: .leading
                ) {
                    projectPopoverContent(for: item)
                }
            }

            if totalItems > pageSize {
                paginationControls
            }
        }
        .listStyle(.plain)
        .scrollContentBackground(.hidden)
        .background(Color.appBackground)
        .refreshable { await loadContent() }
    }

    private var contentGrid: some View {
        ScrollView {
            VStack(spacing: Spacing.md) {
                LazyVGrid(columns: columns, spacing: Spacing.sm) {
                    // Offline queue cards first
                    ForEach(OfflineQueueService.shared.items) { item in
                        OfflineQueueCard(item: item)
                    }

                    // Remote content
                    ForEach(filteredItems) { item in
                        NavigationLink(value: item) {
                            ContentCard(item: item)
                        }
                        .buttonStyle(.plain)
                        .contextMenu { itemContextMenu(item) }
                    }
                }
                .padding(.horizontal)

                if totalItems > pageSize {
                    paginationControls
                }
            }
            .padding(.vertical)
        }
        .background(Color.appBackground)
        .refreshable { await loadContent() }
    }

    @ViewBuilder
    private func itemContextMenu(_ item: ContentItem) -> some View {
        Button("Add to Bundle", systemImage: "plus.rectangle.on.folder") {
            appState.bundleBuilderItemIds.append(item.id)
        }
        Button("Delete", systemImage: "trash", role: .destructive) {
            Task { await deleteContent(item) }
        }
    }

    // MARK: - Project Popover

    private func projectPopoverContent(for item: ContentItem) -> some View {
        VStack(alignment: .leading, spacing: 0) {
            ForEach(appState.projects) { project in
                Button {
                    Task { await toggleProject(item: item, projectId: project.id) }
                } label: {
                    HStack(spacing: Spacing.xs) {
                        Image(systemName: "folder.fill")
                            .font(.caption)
                            .foregroundStyle(Color.accentPurple)
                        Text(project.name)
                            .font(.subheadline)
                            .foregroundStyle(Color.textPrimary)
                        Spacer()
                        if item.projectIds.contains(project.id) {
                            Image(systemName: "checkmark")
                                .font(.caption)
                                .foregroundStyle(Color.accentCyan)
                        }
                    }
                    .padding(.horizontal, Spacing.md)
                    .padding(.vertical, Spacing.sm)
                }
                .buttonStyle(.plain)

                if project.id != appState.projects.last?.id {
                    Divider().padding(.horizontal, Spacing.md)
                }
            }
        }
        .padding(.vertical, Spacing.xs)
        .frame(minWidth: 180)
        .background {
            if #available(iOS 26, *) {
                RoundedRectangle(cornerRadius: Radius.md)
                    .fill(.ultraThinMaterial)
                    .glassEffect(.regular, in: .rect(cornerRadius: Radius.md))
            } else {
                RoundedRectangle(cornerRadius: Radius.md)
                    .fill(.ultraThinMaterial)
            }
        }
        .presentationCompactAdaptation(.popover)
    }

    // MARK: - Project Filter Bar

    private var projectFilterBar: some View {
        ScrollView(.horizontal, showsIndicators: false) {
            HStack(spacing: Spacing.xs) {
                TagBadge(
                    name: "All",
                    isSelected: appState.selectedProjectId == nil
                ) {
                    appState.selectedProjectId = nil
                }

                ForEach(appState.projects) { project in
                    TagBadge(
                        name: "\(project.name) (\(project.contentCount))",
                        isSelected: appState.selectedProjectId == project.id
                    ) {
                        appState.selectedProjectId = project.id
                    }
                    .contextMenu {
                        Button("Rename", systemImage: "pencil") {
                            projectToModify = project
                            projectAlertName = project.name
                            showRenameProjectAlert = true
                        }
                        Button("Delete", systemImage: "trash", role: .destructive) {
                            projectToModify = project
                            showDeleteProjectConfirmation = true
                        }
                    }
                }

                Button {
                    projectAlertName = ""
                    showCreateProjectAlert = true
                } label: {
                    Image(systemName: "plus")
                        .font(.caption)
                        .fontWeight(.semibold)
                        .foregroundStyle(Color.textSecondary)
                        .padding(.horizontal, Spacing.xs)
                        .padding(.vertical, Spacing.xxs)
                        .background(Color.surfaceSecondary)
                        .clipShape(Capsule())
                        .overlay(Capsule().stroke(Color.borderColor, lineWidth: 0.5))
                }
            }
            .padding(.horizontal)
            .padding(.vertical, Spacing.xs)
        }
    }

    @ViewBuilder
    private var tagFilterBar: some View {
        if !tags.isEmpty {
            ScrollView(.horizontal, showsIndicators: false) {
                HStack(spacing: Spacing.xs) {
                    ForEach(tags) { tag in
                        TagBadge(
                            name: "\(tag.name) (\(tag.usageCount))",
                            isSelected: selectedTags.contains(tag.name)
                        ) {
                            toggleTag(tag.name)
                        }
                    }
                }
                .padding(.horizontal)
                .padding(.vertical, Spacing.xs)
            }
        }
    }

    private var paginationControls: some View {
        HStack {
            Button("Previous") {
                currentPage -= 1
                Task { await loadContent() }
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
                Task { await loadContent() }
            }
            .foregroundStyle(Color.accentCyan)
            .disabled(currentPage >= totalPages)
        }
        .listRowBackground(Color.surfacePrimary)
    }

    // MARK: - Actions

    private func toggleTag(_ name: String) {
        if selectedTags.contains(name) {
            selectedTags.remove(name)
        } else {
            selectedTags.insert(name)
        }
    }

    private func loadInitialData() async {
        await withTaskGroup(of: Void.self) { group in
            group.addTask { await loadContent() }
            group.addTask { await loadTags() }
            group.addTask { await loadProjects() }
        }
    }

    @MainActor
    private func loadContent() async {
        isLoading = true
        error = nil
        do {
            let response = try await ContentService.shared.listContent(
                page: currentPage,
                pageSize: pageSize,
                projectId: appState.selectedProjectId
            )
            items = response.items
            totalItems = response.total
        } catch {
            self.error = error.localizedDescription
        }
        isLoading = false
    }

    @MainActor
    private func loadTags() async {
        do {
            let response = try await TagService.shared.getTags()
            tags = response.tags
        } catch {
            // Tags are non-critical; silently fail
        }
    }

    @MainActor
    private func loadProjects() async {
        do {
            let response = try await ProjectService.shared.listProjects()
            appState.projects = response.items
        } catch {
            // Projects bar is non-critical; silently fail
        }
    }

    @MainActor
    private func deleteContent(_ item: ContentItem) async {
        do {
            try await ContentService.shared.deleteContent(id: item.id)
            items.removeAll { $0.id == item.id }
            totalItems = max(0, totalItems - 1)
            appState.showToast("Content deleted")
        } catch {
            appState.showToast("Failed to delete: \(error.localizedDescription)", isError: true)
        }
    }

    @MainActor
    private func toggleProject(item: ContentItem, projectId: String) async {
        do {
            if item.projectIds.contains(projectId) {
                try await ProjectService.shared.removeContent(projectId: projectId, contentId: item.id)
            } else {
                try await ProjectService.shared.addContent(projectId: projectId, contentId: item.id)
            }
            await loadContent()
            await loadProjects()
        } catch {
            appState.showToast("Failed: \(error.localizedDescription)", isError: true)
        }
    }

    // MARK: - Project Actions

    @MainActor
    private func createProject() async {
        let name = projectAlertName.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !name.isEmpty else { return }
        do {
            let project = try await ProjectService.shared.createProject(
                ProjectCreate(name: name, description: nil)
            )
            appState.projects.append(project)
            appState.selectedProjectId = project.id
            appState.showToast("Project created")
        } catch {
            appState.showToast("Failed to create project: \(error.localizedDescription)", isError: true)
        }
        projectAlertName = ""
    }

    @MainActor
    private func renameProject() async {
        guard let project = projectToModify else { return }
        let name = projectAlertName.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !name.isEmpty else { return }
        do {
            let updated = try await ProjectService.shared.updateProject(
                id: project.id,
                request: ProjectUpdate(name: name)
            )
            if let index = appState.projects.firstIndex(where: { $0.id == project.id }) {
                appState.projects[index] = updated
            }
            appState.showToast("Project renamed")
        } catch {
            appState.showToast("Failed to rename: \(error.localizedDescription)", isError: true)
        }
        projectAlertName = ""
        projectToModify = nil
    }

    @MainActor
    private func deleteProject() async {
        guard let project = projectToModify else { return }
        do {
            try await ProjectService.shared.deleteProject(id: project.id)
            appState.projects.removeAll { $0.id == project.id }
            if appState.selectedProjectId == project.id {
                appState.selectedProjectId = nil
            }
            appState.showToast("Project deleted")
        } catch {
            appState.showToast("Failed to delete project: \(error.localizedDescription)", isError: true)
        }
        projectToModify = nil
    }
}
