import SwiftUI

// MARK: - BundleConfigSheet

/// Processing configuration sheet for launching AI processing on a bundle.
struct BundleConfigSheet: View {

    let bundleId: String

    @Environment(\.dismiss) private var dismiss
    @Environment(AppState.self) private var appState

    // MARK: - State

    @State private var processingType: ProcessingType = .summary
    @State private var outputLanguage: OutputLanguage = .en
    @State private var customInstructions = ""
    @State private var systemPrompt = ""
    @State private var isLoadingPrompt = false
    @State private var isSubmitting = false

    // MARK: - Body

    var body: some View {
        NavigationStack {
            Form {
                processingTypeSection
                languageSection
                systemPromptSection
                customInstructionsSection
                submitSection
            }
            .scrollContentBackground(.hidden)
            .background(Color.appBackground)
            .navigationTitle("Process Bundle")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button("Cancel") { dismiss() }
                        .foregroundStyle(Color.accentCyan)
                }
            }
            .task { await loadSystemPrompt() }
            .onChange(of: outputLanguage) { _, _ in
                Task { await loadSystemPrompt() }
            }
            .onChange(of: processingType) { _, _ in
                Task { await loadSystemPrompt() }
            }
        }
    }

    // MARK: - Sections

    private var processingTypeSection: some View {
        Section {
            ProcessingTypeSelector(selected: $processingType)
                .listRowBackground(Color.surfacePrimary)
        } header: {
            DarkSectionHeader(title: "Processing Type")
        }
    }

    private var languageSection: some View {
        Section {
            Picker("Language", selection: $outputLanguage) {
                ForEach(OutputLanguage.allCases) { lang in
                    languagePickerRow(lang)
                        .tag(lang)
                }
            }
            .pickerStyle(.menu)
            .foregroundStyle(Color.textPrimary)
            .listRowBackground(Color.surfacePrimary)
        } header: {
            DarkSectionHeader(title: "Output Language")
        }
    }

    private func languagePickerRow(_ lang: OutputLanguage) -> some View {
        HStack {
            Text(lang.flag)
            Text(lang.displayName)
        }
    }

    private var systemPromptSection: some View {
        Section {
            promptContent
        } header: {
            DarkSectionHeader(title: "System Prompt")
        } footer: {
            Text("Loaded from server based on processing type and language.")
                .foregroundStyle(Color.textTertiary)
        }
    }

    @ViewBuilder
    private var promptContent: some View {
        if isLoadingPrompt {
            HStack {
                ProgressView()
                    .controlSize(.small)
                    .tint(Color.accentCyan)
                Text("Loading prompt...")
                    .font(.subheadline)
                    .foregroundStyle(Color.textSecondary)
            }
            .listRowBackground(Color.surfacePrimary)
        } else if systemPrompt.isEmpty {
            Text("No system prompt available")
                .font(.subheadline)
                .foregroundStyle(Color.textSecondary)
                .listRowBackground(Color.surfacePrimary)
        } else {
            TextEditor(text: $systemPrompt)
                .frame(minHeight: 100)
                .font(.caption)
                .foregroundStyle(Color.textPrimary)
                .scrollContentBackground(.hidden)
                .listRowBackground(Color.surfacePrimary)
        }
    }

    private var customInstructionsSection: some View {
        Section {
            TextEditor(text: $customInstructions)
                .frame(minHeight: 80)
                .foregroundStyle(Color.textPrimary)
                .scrollContentBackground(.hidden)
                .listRowBackground(Color.surfacePrimary)
        } header: {
            DarkSectionHeader(title: "Custom Instructions (Optional)")
        }
    }

    private var submitSection: some View {
        Section {
            Button {
                Task { await submit() }
            } label: {
                submitButtonLabel
            }
            .buttonStyle(.neon)
            .listRowBackground(Color.clear)
            .listRowInsets(EdgeInsets(top: 8, leading: 0, bottom: 8, trailing: 0))
            .disabled(isSubmitting || systemPrompt.isEmpty)
        }
    }

    private var submitButtonLabel: some View {
        HStack {
            Spacer()
            if isSubmitting {
                ProgressView()
                    .tint(.white)
            } else {
                Label("Start Processing", systemImage: "sparkles")
                    .fontWeight(.semibold)
            }
            Spacer()
        }
    }

    // MARK: - Actions

    @MainActor
    private func loadSystemPrompt() async {
        isLoadingPrompt = true
        do {
            let prompts = try await PromptService.shared.getSystemPrompts(
                language: outputLanguage.rawValue
            )
            let typeKey = processingType.rawValue
            systemPrompt = prompts[typeKey]?["prompt"] ?? ""
        } catch {
            systemPrompt = ""
        }
        isLoadingPrompt = false
    }

    @MainActor
    private func submit() async {
        isSubmitting = true
        do {
            let config = BundleProcessConfig(
                processingType: processingType.rawValue,
                outputLanguage: outputLanguage.rawValue,
                customInstructions: customInstructions.isEmpty ? nil : customInstructions,
                systemPrompt: systemPrompt
            )
            let attempt = try await BundleService.shared.processBundle(
                id: bundleId,
                config: config
            )
            if let jobId = attempt.jobId {
                appState.activeJobIds.insert(jobId)
                JobPollingService.shared.startPolling(jobId: jobId)
            }
            appState.showToast("Processing started")
            dismiss()
        } catch {
            appState.showToast("Failed: \(error.localizedDescription)", isError: true)
        }
        isSubmitting = false
    }
}
