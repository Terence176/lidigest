# LiDigest iOS 原生 App 上架 TestFlight 指南

`ios-app/` 是一个完整的原生 SwiftUI iOS 工程，具备：
- **iOS 钥匙串加密保存登录密码**：自动处理 HTTP Basic Auth，打开即进，绝不弹出 Safari 登录框；
- **原生下拉刷新 + 原生外链浏览（SFSafariViewController）**：点论文 DOI / OA PDF / Gemini 时在原生抽屉里打开，不丢失阅读位置；
- **1024x1024 无透明通道 RGB 图标**：符合 App Store Connect 审核规范；
- **云端热更新**：后续你在电脑上热更新上海云服务器后，iPhone 上的 TestFlight App 打开即自动显示最新功能和界面，**无需重复打包审核**。

---

## 方式 A：如果你手边有 Mac（最快，2 分钟上 TestFlight）
1. 在 Mac 上安装 XcodeGen（如未安装）：`brew install xcodegen`
2. 进入 `ios-app/` 目录运行 `xcodegen generate`，双击打开生成的 `LiDigest.xcodeproj`。
3. 在 Xcode -> Signing & Capabilities 勾选 **Automatically manage signing**，选你的 Apple Developer Team，把 Bundle Identifier 改成你 App Store Connect 里创建的 ID（例如 `com.你的名字.lidigest`）。
4. 顶部选 `Any iOS Device (arm64)` → 菜单栏点 **Product → Archive** → **Distribute App → TestFlight & App Store**，上传 3 分钟后就能在 iPhone 的 TestFlight 里安装！

---

## 方式 B：纯 Windows 电脑（用 GitHub Actions 云端 Mac 自动打包上传 TestFlight）
1. 在 App Store Connect 建一个新 App（记录你的 Bundle ID 和 Team ID），并创建一个 App Store Connect API Key（`.p8` 文件、Key ID、Issuer ID）。
2. 把本项目推送到你的一个 **私有 GitHub 仓库**。
3. 在仓库 `Settings → Secrets and variables → Actions` 填入以下 Secrets：
   - `APPLE_TEAM_ID`
   - `APPLE_CERT_P12_BASE64`（你的 Apple Distribution `.p12` 证书 Base64）
   - `APPLE_CERT_P12_PASSWORD`
   - `APPLE_PROVISIONING_PROFILE_BASE64`（App Store 分发 `.mobileprovision` Base64）
   - `APPLE_PROFILE_NAME`（描述文件名称）
   - `KEYCHAIN_PASSWORD`（随便填一个字符串如 `build123`）
   - `ASC_KEY_ID`、`ASC_ISSUER_ID`、`ASC_KEY_P8_BASE64`
4. 在 GitHub 仓库的 **Actions** 页点击 **Build & Upload LiDigest iOS to TestFlight → Run workflow**，约 5 分钟后自动打包上传到你的 TestFlight！
