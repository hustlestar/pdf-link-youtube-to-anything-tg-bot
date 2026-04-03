import SwiftUI

// MARK: - AddContentSheet

/// Sheet for adding new content via URL input or PDF file upload.
struct AddContentSheet: View {

    @Environment(\.dismiss) private var dismiss
    @Environment(AppState.self) private var appState

    var onAdded: (() -> Void)?

    // MARK: - State

    @State private var url = ""
    @State private var sourceType: SourceType = .web
    @State private var forceReprocess = false
    @State private var targetLanguage: OutputLanguage?
    @State private var isSubmitting = false
    @State private var showDocumentPicker = false

    // MARK: - Constants

    /// Source types available for URL-based input.
    private static let urlSourceTypes: [SourceType] = [.youtube, .pdfUrl, .web, .instagram, .twitter]

    // MARK: - Body

    var body: some View {
        NavigationStack {
            Form {
                sourceTypeSection
                urlSection
                pdfUploadSection
                optionsSection
                submitSection
            }
            .scrollContentBackground(.hidden)
            .background(Color.appBackground)
            .navigationTitle("Add Content")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button("Cancel") { dismiss() }
                        .foregroundStyle(Color.accentCyan)
                }
            }
            .sheet(isPresented: $showDocumentPicker) {
                DocumentPicker { fileURL in
                    Task { await uploadPDF(from: fileURL) }
                }
            }
        }
    }

    // MARK: - Sections

    private var sourceTypeSection: some View {
        Section {
            Picker("Type", selection: $sourceType) {
                ForEach(Self.urlSourceTypes, id: \.self) { type in
                    Label(type.displayName, systemImage: type.systemImage)
                        .tag(type)
                }
            }
            .pickerStyle(.segmented)
            .listRowBackground(Color.surfacePrimary)
        } header: {
            DarkSectionHeader(title: "Source Type")
        }
    }

    private var urlSection: some View {
        Section {
            TextField("Paste URL here...", text: $url)
                .textContentType(.URL)
                .autocorrectionDisabled()
                .textInputAutocapitalization(.never)
                .foregroundStyle(Color.textPrimary)
                .listRowBackground(Color.surfacePrimary)
        } header: {
            DarkSectionHeader(title: "URL")
        }
    }

    private var pdfUploadSection: some View {
        Section {
            Button {
                showDocumentPicker = true
            } label: {
                Label("Upload PDF File", systemImage: "doc.badge.plus")
                    .foregroundStyle(Color.accentCyan)
            }
            .listRowBackground(Color.surfacePrimary)
        }
    }

    private var optionsSection: some View {
        Section {
            Toggle("Force Reprocess", isOn: $forceReprocess)
                .tint(Color.accentCyan)
                .foregroundStyle(Color.textPrimary)
                .listRowBackground(Color.surfacePrimary)

            Picker("Target Language", selection: $targetLanguage) {
                Text("Auto-detect").tag(OutputLanguage?.none)
                ForEach(OutputLanguage.allCases) { lang in
                    Text(lang.displayName).tag(Optional(lang))
                }
            }
            .foregroundStyle(Color.textPrimary)
            .listRowBackground(Color.surfacePrimary)
        } header: {
            DarkSectionHeader(title: "Options")
        }
    }

    private var submitSection: some View {
        Section {
            Button {
                Task { await submitURL() }
            } label: {
                HStack {
                    Spacer()
                    if isSubmitting {
                        ProgressView()
                            .tint(.white)
                    } else {
                        Text("Add Content")
                            .fontWeight(.semibold)
                    }
                    Spacer()
                }
            }
            .buttonStyle(.neon)
            .listRowBackground(Color.clear)
            .listRowInsets(EdgeInsets(top: 8, leading: 0, bottom: 8, trailing: 0))
            .disabled(trimmedURL.isEmpty || isSubmitting)
        }
    }

    // MARK: - Helpers

    private var trimmedURL: String {
        url.trimmingCharacters(in: .whitespacesAndNewlines)
    }

    // MARK: - Actions

    @MainActor
    private func submitURL() async {
        let trimmed = trimmedURL
        guard !trimmed.isEmpty else { return }

        // If offline, queue locally for later submission
        guard NetworkMonitor.shared.isConnected else {
            OfflineQueueService.shared.enqueue(
                url: trimmed,
                sourceType: sourceType.rawValue,
                targetLanguage: targetLanguage?.rawValue
            )
            appState.showToast("Queued — will sync when connected")
            onAdded?()
            dismiss()
            return
        }

        isSubmitting = true
        do {
            let request = ContentCreateFromURL(
                url: trimmed,
                sourceType: sourceType.rawValue,
                forceReprocess: forceReprocess,
                targetLanguage: targetLanguage?.rawValue
            )
            _ = try await ContentService.shared.createFromURL(request)
            appState.showToast("Content added")
            onAdded?()
            dismiss()
        } catch {
            appState.showToast("Failed: \(error.localizedDescription)", isError: true)
        }
        isSubmitting = false
    }

    @MainActor
    private func uploadPDF(from fileURL: URL) async {
        isSubmitting = true
        guard fileURL.startAccessingSecurityScopedResource() else {
            appState.showToast("Cannot access file", isError: true)
            isSubmitting = false
            return
        }
        defer { fileURL.stopAccessingSecurityScopedResource() }

        do {
            let data = try Data(contentsOf: fileURL)
            _ = try await ContentService.shared.uploadPDF(
                data: data,
                fileName: fileURL.lastPathComponent,
                forceReprocess: forceReprocess
            )
            appState.showToast("PDF uploaded")
            onAdded?()
            dismiss()
        } catch {
            appState.showToast("Upload failed: \(error.localizedDescription)", isError: true)
        }
        isSubmitting = false
    }
}
