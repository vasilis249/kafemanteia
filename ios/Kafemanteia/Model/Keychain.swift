import Foundation
import Security

/// Small records that stay on the phone even when the app is deleted.
enum Keychain {
    enum Item: String, CaseIterable {
        case free   // the mark that the free reading of this phone is used: it does not move to another phone
        case ledger // readings that were paid for: they move along with an encrypted backup
        case probe
    }
    private static let service = "kafemanteia"
    private static func query(_ item: Item) -> [CFString: Any] { [kSecClass: kSecClassGenericPassword, kSecAttrService: service, kSecAttrAccount: item.rawValue] }

    static func read(_ item: Item) -> Data? {
        var q = query(item), found: CFTypeRef?
        q[kSecReturnData] = true
        return SecItemCopyMatching(q as CFDictionary, &found) == errSecSuccess ? found as? Data : nil
    }

    @discardableResult
    static func write(_ data: Data, _ item: Item) -> Bool {
        let change = [kSecValueData: data] as CFDictionary
        let status = SecItemUpdate(query(item) as CFDictionary, change)
        if status != errSecItemNotFound { return status == errSecSuccess }
        var q = query(item)
        q[kSecValueData] = data
        q[kSecAttrAccessible] = item == .ledger ? kSecAttrAccessibleAfterFirstUnlock : kSecAttrAccessibleAfterFirstUnlockThisDeviceOnly
        return SecItemAdd(q as CFDictionary, nil) == errSecSuccess
    }

    #if DEBUG
    static func wipe() { for item in Item.allCases { SecItemDelete(query(item) as CFDictionary) } }
    #endif
}
