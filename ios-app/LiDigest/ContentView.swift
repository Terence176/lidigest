import SwiftUI

struct ExternalLinkItem: Identifiable {
    let id = UUID()
    let url: URL
}

struct ContentView: View {
    @EnvironmentObject private var config: ServerConfigStore
    @State private var isLoading = false
    @State private var loadError: String?
    @State private var reloadTrigger = 0
    @State private var showServerSheet = false
    @State private var externalLink: ExternalLinkItem?

    var body: some View {
        NavigationStack {
            ZStack {
                Color(red: 15/255, green: 23/255, blue: 42/255).ignoresSafeArea()

                if config.isConfigured {
                    LiDigestWebView(
                        urlString: config.serverURL,
                        username: config.username,
                        password: config.password,
                        isLoading: $isLoading,
                        loadError: $loadError,
                        reloadTrigger: $reloadTrigger,
                        onOpenExternalURL: { url in
                            let host = (url.host ?? "").lowercased()
                            let scheme = (url.scheme ?? "").lowercased()
                            // Jump directly into native Gemini iOS App via Universal Link (or non-http schemes)
                            if host.contains("gemini.google.com") || (scheme != "http" && scheme != "https") {
                                UIApplication.shared.open(url, options: [:], completionHandler: nil)
                            } else {
                                externalLink = ExternalLinkItem(url: url)
                            }
                        }
                    )
                    .ignoresSafeArea(edges: .bottom)

                    if let err = loadError {
                        VStack(spacing: 14) {
                            Image(systemName: "wifi.exclamationmark")
                                .font(.system(size: 40))
                                .foregroundStyle(.orange)
                            Text("无法连接到上海云服务器")
                                .font(.headline)
                                .foregroundStyle(.white)
                            Text(err)
                                .font(.caption)
                                .foregroundStyle(.secondary)
                                .multilineTextAlignment(.center)
                                .padding(.horizontal)
                            HStack(spacing: 12) {
                                Button("重试连接") {
                                    loadError = nil
                                    reloadTrigger += 1
                                }
                                .buttonStyle(.borderedProminent)
                                Button("检查密码/地址") {
                                    showServerSheet = true
                                }
                                .buttonStyle(.bordered)
                            }
                        }
                        .padding(24)
                        .background(.ultraThinMaterial, in: RoundedRectangle(cornerRadius: 16))
                        .padding()
                    }
                } else {
                    SetupWelcomeView(onSaved: {
                        reloadTrigger += 1
                    })
                }
            }
            .navigationTitle("LiDigest")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .topBarLeading) {
                    if isLoading {
                        ProgressView().tint(.white)
                    }
                }
                ToolbarItemGroup(placement: .topBarTrailing) {
                    if config.isConfigured {
                        Button {
                            reloadTrigger += 1
                        } label: {
                            Image(systemName: "arrow.clockwise")
                        }
                        Button {
                            showServerSheet = true
                        } label: {
                            Image(systemName: "gearshape")
                        }
                    }
                }
            }
            .sheet(isPresented: $showServerSheet) {
                ServerSettingsSheet(onSaved: {
                    showServerSheet = false
                    loadError = nil
                    reloadTrigger += 1
                })
                .environmentObject(config)
            }
            .sheet(item: $externalLink) { item in
                SafariSheet(url: item.url)
                    .ignoresSafeArea()
            }
        }
    }
}

struct SetupWelcomeView: View {
    @EnvironmentObject private var config: ServerConfigStore
    let onSaved: () -> Void
    @State private var urlInput = ""
    @State private var userInput = ""
    @State private var passInput = ""

    var body: some View {
        VStack(spacing: 20) {
            ZStack {
                RoundedRectangle(cornerRadius: 20)
                    .fill(LinearGradient(colors: [.blue, .green], startPoint: .topLeading, endPoint: .bottomTrailing))
                    .frame(width: 76, height: 76)
                Text("Li")
                    .font(.system(size: 34, weight: .heavy))
                    .foregroundStyle(.white)
            }

            Text("LiDigest · 锂电顶刊日读")
                .font(.title2.bold())
                .foregroundStyle(.white)
            Text("首次打开请输入你的上海云服务器登录密码（自动加密保存在 iOS 钥匙串中，后续免密直连）")
                .font(.footnote)
                .foregroundStyle(.secondary)
                .multilineTextAlignment(.center)
                .padding(.horizontal, 24)

            VStack(spacing: 12) {
                TextField("服务器地址（如 http://IP:8765）", text: $urlInput)
                    .textInputAutocapitalization(.never)
                    .autocorrectionDisabled()
                    .padding(12)
                    .background(Color.white.opacity(0.08), in: RoundedRectangle(cornerRadius: 10))

                TextField("账号", text: $userInput)
                    .textInputAutocapitalization(.never)
                    .autocorrectionDisabled()
                    .padding(12)
                    .background(Color.white.opacity(0.08), in: RoundedRectangle(cornerRadius: 10))

                SecureField("访问密码", text: $passInput)
                    .padding(12)
                    .background(Color.white.opacity(0.08), in: RoundedRectangle(cornerRadius: 10))
            }
            .padding(.horizontal, 24)

            Button {
                config.serverURL = urlInput.trimmingCharacters(in: .whitespacesAndNewlines)
                config.username = userInput.trimmingCharacters(in: .whitespacesAndNewlines)
                config.password = passInput
                onSaved()
            } label: {
                Text("连接 LiDigest 云端服务")
                    .font(.headline)
                    .frame(maxWidth: .infinity)
                    .padding(.vertical, 12)
            }
            .buttonStyle(.borderedProminent)
            .disabled(passInput.isEmpty || urlInput.isEmpty)
            .padding(.horizontal, 24)
        }
        .onAppear {
            urlInput = config.serverURL
            userInput = config.username
            passInput = config.password
        }
    }
}

struct ServerSettingsSheet: View {
    @EnvironmentObject private var config: ServerConfigStore
    let onSaved: () -> Void
    @State private var urlInput = ""
    @State private var userInput = ""
    @State private var passInput = ""

    var body: some View {
        NavigationStack {
            Form {
                Section("云端服务器连接（保存在 iOS 钥匙串）") {
                    TextField("服务器地址（如 http://IP:8765）", text: $urlInput)
                        .textInputAutocapitalization(.never)
                        .autocorrectionDisabled()
                    TextField("账号", text: $userInput)
                        .textInputAutocapitalization(.never)
                        .autocorrectionDisabled()
                    SecureField("访问密码", text: $passInput)
                }
                Section {
                    Button("保存并重新连接") {
                        config.serverURL = urlInput.trimmingCharacters(in: .whitespacesAndNewlines)
                        config.username = userInput.trimmingCharacters(in: .whitespacesAndNewlines)
                        config.password = passInput
                        onSaved()
                    }
                    .frame(maxWidth: .infinity)
                }
            }
            .navigationTitle("服务器设置")
            .navigationBarTitleDisplayMode(.inline)
            .onAppear {
                urlInput = config.serverURL
                userInput = config.username
                passInput = config.password
            }
        }
    }
}
