import SwiftUI

// MARK: - ProcessingSheet

/// Sheet for configuring and launching an AI processing job against a content item.
struct ProcessingSheet: View {

    let contentId: String

    @Environment(\.dismiss) private var dismiss
    @Environment(AppState.self) private var appState

    // MARK: - State

    @State private var processingType: ProcessingType = .summary
    @State private var outputLanguage: OutputLanguage = .en
    @State private var customPrompt = ""
    @State private var isSubmitting = false

    // MARK: - Body

    var body: some View {
        NavigationStack {
            Form {
                processingTypeSection
                languageSection
                customInstructionsSection
                submitSection
            }
            .scrollContentBackground(.hidden)
            .background(Color.appBackground)
            .navigationTitle("Process with AI")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button("Cancel") { dismiss() }
                        .foregroundStyle(Color.accentCyan)
                }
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
                    HStack {
                        Text(lang.flag)
                        Text(lang.displayName)
                    }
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

    private var customInstructionsSection: some View {
        Section {
            TextEditor(text: $customPrompt)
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
            .buttonStyle(.neon)
            .listRowBackground(Color.clear)
            .listRowInsets(EdgeInsets(top: 8, leading: 0, bottom: 8, trailing: 0))
            .disabled(isSubmitting)
        }
    }

    // MARK: - Actions

    @MainActor
    private func submit() async {
        isSubmitting = true
        do {
            let request = JobCreate(
                contentId: contentId,
                processingType: processingType.rawValue,
                userPrompt: customPrompt.isEmpty ? nil : customPrompt,
                outputLanguage: outputLanguage.rawValue
            )
            let job = try await JobService.shared.createJob(request)
            appState.activeJobIds.insert(job.id)
            JobPollingService.shared.startPolling(jobId: job.id)
            appState.showToast("Processing started")
            dismiss()
        } catch {
            appState.showToast("Failed: \(error.localizedDescription)", isError: true)
        }
        isSubmitting = false
    }
}
