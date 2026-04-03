import Network
import Foundation

// MARK: - NetworkMonitor

/// Observes network path and triggers offline queue submission on reconnect.
@Observable
final class NetworkMonitor {

    static let shared = NetworkMonitor()

    private(set) var isConnected = true

    private let monitor = NWPathMonitor()

    private init() {
        monitor.pathUpdateHandler = { path in
            let connected = path.status == .satisfied
            Task { @MainActor [weak self] in
                guard let self else { return }
                let wasConnected = self.isConnected
                self.isConnected = connected
                if connected && !wasConnected {
                    await OfflineQueueService.shared.submitAll()
                }
            }
        }
        monitor.start(queue: DispatchQueue(label: "dev.contentforge.network", qos: .background))
    }
}
