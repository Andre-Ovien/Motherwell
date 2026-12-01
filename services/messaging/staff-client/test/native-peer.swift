import Foundation
import Security

/// Synthetic endpoint harness using the identical official SDK and engine as
/// the iOS app. stdin/stdout are private client transport, never relay logs.
@main
struct NativeCryptoPeer {
  static func main() throws {
    guard CommandLine.arguments.count == 3,
      CommandLine.arguments[2].hasPrefix("com.motherwell.e2ee-test.")
    else { exit(2) }
    let directory = URL(fileURLWithPath: CommandLine.arguments[1], isDirectory: true)
    let service = CommandLine.arguments[2]
    var engine = try MessageCryptoEngine(rootDirectory: directory, keychainService: service)
    while let line = readLine() {
      do {
        guard let data = line.data(using: .utf8),
          let input = try JSONSerialization.jsonObject(with: data) as? [String: Any],
          let method = input["method"] as? String
        else { throw MessageCryptoEngine.BoundaryError.invalidArguments }
        if method == "purgeSyntheticState" {
          engine = try MessageCryptoEngine(rootDirectory: directory, keychainService: service)
          SecItemDelete(
            [kSecClass as String: kSecClassGenericPassword, kSecAttrService as String: service]
              as CFDictionary)
          try FileManager.default.removeItem(at: directory)
          print("{\"ok\":true,\"result\":null}")
          fflush(stdout)
          continue
        }
        let result = try engine.invoke(method, input["arguments"] as? [String: Any] ?? [:])
        let output = try JSONSerialization.data(
          withJSONObject: ["ok": true, "result": result ?? NSNull()], options: [.sortedKeys])
        print(String(data: output, encoding: .utf8)!)
      } catch {
        // No arbitrary exception description can escape the native endpoint.
        let code =
          (error as? MessageCryptoEngine.BoundaryError).map { String(describing: $0) }
          ?? "sdk_rejected"
        print("{\"ok\":false,\"error\":\"\(code)\"}")
      }
      fflush(stdout)
    }
  }
}
