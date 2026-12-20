import Foundation
import Security

final class ServerConfigStore: ObservableObject {
    @Published var serverURL: String {
        didSet { UserDefaults.standard.set(serverURL, forKey: "lidigest_server_url") }
    }
    @Published var username: String {
        didSet { UserDefaults.standard.set(username, forKey: "lidigest_username") }
    }
    @Published var password: String {
        didSet { KeychainHelper.save(password, service: "com.lidigest.app", account: "server_password") }
    }

    init() {
        self.serverURL = UserDefaults.standard.string(forKey: "lidigest_server_url") ?? ""
        self.username = UserDefaults.standard.string(forKey: "lidigest_username") ?? "admin"
        self.password = KeychainHelper.read(service: "com.lidigest.app", account: "server_password") ?? ""
    }

    var isConfigured: Bool {
        !serverURL.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty && !password.isEmpty
    }
}

enum KeychainHelper {
    static func save(_ value: String, service: String, account: String) {
        let data = Data(value.utf8)
        let query: [String: Any] = [
            kSecClass as String: kSecClassGenericPassword,
            kSecAttrService as String: service,
            kSecAttrAccount as String: account,
        ]
        SecItemDelete(query as CFDictionary)
        var attrs = query
        attrs[kSecValueData as String] = data
        SecItemAdd(attrs as CFDictionary, nil)
    }

    static func read(service: String, account: String) -> String? {
        let query: [String: Any] = [
            kSecClass as String: kSecClassGenericPassword,
            kSecAttrService as String: service,
            kSecAttrAccount as String: account,
            kSecReturnData as String: true,
            kSecMatchLimit as String: kSecMatchLimitOne,
        ]
        var result: AnyObject?
        guard SecItemCopyMatching(query as CFDictionary, &result) == errSecSuccess,
              let data = result as? Data else {
            return nil
        }
        return String(data: data, encoding: .utf8)
    }
}
