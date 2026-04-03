import Foundation

extension Date {
    /// Formats as relative time (e.g., "2 hours ago")
    var formattedRelative: String {
        RelativeDateTimeFormatter().localizedString(for: self, relativeTo: .now)
    }
}

extension String {
    /// Formats an ISO8601 date string as relative time (e.g., "2 hours ago")
    var formattedRelative: String {
        let formatter = ISO8601DateFormatter()
        formatter.formatOptions = [.withInternetDateTime, .withFractionalSeconds]

        guard let date = formatter.date(from: self) else {
            // Try without fractional seconds
            formatter.formatOptions = [.withInternetDateTime]
            guard let date = formatter.date(from: self) else { return self }
            return RelativeDateTimeFormatter().localizedString(for: date, relativeTo: .now)
        }
        return RelativeDateTimeFormatter().localizedString(for: date, relativeTo: .now)
    }

    /// Formats as short date (e.g., "Mar 21, 2026")
    var formattedShortDate: String {
        let formatter = ISO8601DateFormatter()
        formatter.formatOptions = [.withInternetDateTime, .withFractionalSeconds]

        guard let date = formatter.date(from: self) else {
            formatter.formatOptions = [.withInternetDateTime]
            guard let date = formatter.date(from: self) else { return self }
            return date.formatted(date: .abbreviated, time: .shortened)
        }
        return date.formatted(date: .abbreviated, time: .shortened)
    }
}
