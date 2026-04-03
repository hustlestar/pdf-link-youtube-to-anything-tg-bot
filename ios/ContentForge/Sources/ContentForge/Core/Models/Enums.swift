import SwiftUI

// MARK: - ProcessingType

enum ProcessingType: String, Codable, CaseIterable, Identifiable {
    case summary
    case mvpPlan = "mvp_plan"
    case contentIdeas = "content_ideas"

    var id: String { rawValue }

    var displayName: String {
        switch self {
        case .summary: "Summary"
        case .mvpPlan: "MVP Plan"
        case .contentIdeas: "Content Ideas"
        }
    }
}

// MARK: - SourceType

enum SourceType: String, Codable, CaseIterable {
    case pdfUrl = "pdf_url"
    case pdfUpload = "pdf_upload"
    case youtube
    case web
    case instagram
    case twitter

    var displayName: String {
        switch self {
        case .pdfUrl: "PDF"
        case .pdfUpload: "PDF Upload"
        case .youtube: "YouTube"
        case .web: "Web"
        case .instagram: "Instagram"
        case .twitter: "Twitter/X"
        }
    }

    var systemImage: String {
        switch self {
        case .pdfUrl, .pdfUpload: "doc.richtext"
        case .youtube: "play.rectangle"
        case .web: "globe"
        case .instagram: "camera"
        case .twitter: "bubble.left"
        }
    }
}

// MARK: - JobStatus

enum JobStatus: String, Codable {
    case pending
    case processing
    case completed
    case failed

    var color: Color {
        switch self {
        case .pending: .yellow
        case .processing: .blue
        case .completed: .green
        case .failed: .red
        }
    }

    var systemImage: String {
        switch self {
        case .pending: "clock"
        case .processing: "arrow.triangle.2.circlepath"
        case .completed: "checkmark.circle.fill"
        case .failed: "xmark.circle.fill"
        }
    }
}

// MARK: - OutputLanguage

enum OutputLanguage: String, Codable, CaseIterable, Identifiable {
    case en, ru, es

    var id: String { rawValue }

    var displayName: String {
        switch self {
        case .en: "English"
        case .ru: "Russian"
        case .es: "Spanish"
        }
    }

    var flag: String {
        switch self {
        case .en: "\u{1f1fa}\u{1f1f8}"
        case .ru: "\u{1f1f7}\u{1f1fa}"
        case .es: "\u{1f1ea}\u{1f1f8}"
        }
    }
}

// MARK: - ContentDisplayStatus

/// Unified lifecycle status for content items, combining extraction state,
/// job activity, and user-viewed state into a single visual signal.
enum ContentDisplayStatus {
    case offlineQueued  // black  — stored locally, no connectivity
    case extracting     // red   — backend is extracting content
    case processing     // yellow — AI job actively running for this content
    case ready          // green  — completed result available, not yet viewed
    case viewed         // cyan   — user has opened and read the result
    case failed         // red/60% — extraction or job failed

    var borderColor: Color {
        switch self {
        case .offlineQueued: .black
        case .extracting: .accentRed
        case .processing: .accentYellow
        case .ready: .accentGreen
        case .viewed: .accentCyan
        case .failed: Color.accentRed.opacity(0.6)
        }
    }

    var label: String {
        switch self {
        case .offlineQueued: "Queued"
        case .extracting: "Extracting"
        case .processing: "Processing"
        case .ready: "Ready"
        case .viewed: "Viewed"
        case .failed: "Failed"
        }
    }
}
