import Foundation

// MARK: - OfflineQueueItem

struct OfflineQueueItem: Codable, Identifiable {
    let id: String
    let url: String
    let sourceType: String
    let targetLanguage: String?
    let addedAt: Date

    var displayTitle: String {
        URL(string: url)?.host ?? url
    }

    var sourceTypeEnum: SourceType? {
        SourceType(rawValue: sourceType)
    }
}

// MARK: - OfflineQueueService

@Observable
final class OfflineQueueService {

    static let shared = OfflineQueueService()

    private static let storageKey = "contentforge.offlineQueue"

    private(set) var items: [OfflineQueueItem] = []

    private init() {
        load()
    }

    // MARK: - Public Methods

    func enqueue(url: String, sourceType: String, targetLanguage: String?) {
        let item = OfflineQueueItem(
            id: UUID().uuidString,
            url: url,
            sourceType: sourceType,
            targetLanguage: targetLanguage,
            addedAt: Date()
        )
        items.insert(item, at: 0)
        save()
    }

    @MainActor
    func submitAll() async {
        let pending = items
        for item in pending {
            do {
                let request = ContentCreateFromURL(
                    url: item.url,
                    sourceType: item.sourceType,
                    targetLanguage: item.targetLanguage
                )
                _ = try await ContentService.shared.createFromURL(request)
                remove(id: item.id)
            } catch {
                // Keep in queue on failure — will retry on next reconnect
            }
        }
    }

    func remove(id: String) {
        items.removeAll { $0.id == id }
        save()
    }

    // MARK: - Persistence

    private func load() {
        guard
            let data = UserDefaults.standard.data(forKey: Self.storageKey),
            let decoded = try? JSONDecoder().decode([OfflineQueueItem].self, from: data)
        else { return }
        items = decoded
    }

    private func save() {
        guard let data = try? JSONEncoder().encode(items) else { return }
        UserDefaults.standard.set(data, forKey: Self.storageKey)
    }
}
