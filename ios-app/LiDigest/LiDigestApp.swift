import SwiftUI

@main
struct LiDigestApp: App {
    @StateObject private var config = ServerConfigStore()

    var body: some Scene {
        WindowGroup {
            ContentView()
                .environmentObject(config)
                .preferredColorScheme(.dark)
        }
    }
}
