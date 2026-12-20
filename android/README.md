# 汐音 · Android

独立安装版的应用名和桌面名称都是「汐音」。1.0.1 的包名为 `icu.giftia.xiyin`，版本号为 2，最低支持 Android 7.0。图标是一道海浪和两颗星。应用使用可信网页活动（TWA），由支持这一功能的浏览器打开 [giftia.icu](https://giftia.icu)。登录后沿用网站上的账号、记忆和历史。网页更新会同步到应用。

原版 `icu.giftia.twa` 的签名材料未找回，因此另建了独立安装版，保留旧版的网站关联。两个包可以并存。即使手机还保留旧版，打开汐音时也可能要用原来的口令登录。直接安装这份 APK 不会给原版改名。[安卓签名及升级规则](https://developer.android.com/studio/publish/app-signing) · [网站关联多个应用](https://developer.android.com/training/app-links/configure-assetlinks)

## 安装和验收

将本地 `android/dist/汐音-1.0.1.apk` 传到手机，用文件管理器打开。只对你用来安装的来源授权。安装后点「汐音」，确认进入正式网站，再检查登录、历史、文件选择和声音开关。先保留旧版，直到你确认新应用能用。是否订阅通知由搭档决定。

1.0.1 沿用汐音 1.0.0 的签名，可直接升级。在支持[应用快捷方式](https://developer.android.com/develop/ui/compose/system/shortcuts/creating-shortcuts)的 Android 7.1 及以上桌面，长按图标可进入「声音与表情」或「一起读」。Android 7.0 可以点图标后从网页进入。两条路径都只打开正式站的固定面板，登录信息由站点验证。访客不能打开声音设置。快捷方式不会自动朗读、发消息或更改偏好。安装包不包含账号口令。

2026-12-20 的构建和站点检查结果如下。

| 项目 | 结果 |
|---|---|
| 发布包 | 579,942 字节，SHA-256 为 `a7311b5906a991d2ed30aff1b7ac843de54314f12f84ac3f75a910aa9eb46304` |
| 签名 | 仅一个签名者，Android SDK 的 apksigner 验证 v2、v3 签名，zipalign 对齐通过 |
| 关联 | 两个包的[公开证书指纹](../web/.well-known/assetlinks.json)均在[正式站](https://giftia.icu/.well-known/assetlinks.json)中，公网直接返回 JSON，已比对文件指纹。[Google 网站关联查询](https://developers.google.com/digital-asset-links/reference/rest/v1/assetlinks/check)对汐音返回 `linked=true` |
| 代码检查 | 发布构建成功，Lint 0 个错误。三项提示涉及明确指定启动项名称、构建插件有新版本，以及浏览器需要连接的通知服务。该服务使用 [AndroidX 的浏览器身份核对](https://developer.android.com/reference/androidx/browser/trusted/TrustedWebActivityService) |
| 快捷入口 | 核对最终安装包里两条动作的目标包与启动类。浏览器隔离回放覆盖登录前后、声音关闭、切换访客、保留草稿、v13 升 v14、离线重开和联网恢复 |
| 体验范围 | 本次未连接授权的安卓手机。旧应用的真机测试不能代表新包的冷启动、浏览器支持、通知或播放效果 |

## 从源码构建

正式构建使用 JDK 23、Gradle 8.14.3、Android Gradle 插件 8.13.2、Android SDK Platform 36 和 Build Tools 35.0.0。Gradle 发行包的 [SHA-256 校验值](https://services.gradle.org/distributions/gradle-8.14.3-bin.zip.sha256)为 `bd71102213493060956ec229d946beee57158dbd89d0e62b91bca0fa2c5f3531`。浏览器组件使用 Google Android Browser Helper 2.8.0。仓库默认从 Google 和 Maven Central 解析依赖。这次构建还使用了 Maven Central 的阿里云镜像，最后一次用已缓存材料离线构建。

在仓库根目录运行。PowerShell 7 使用 `JAVA_HOME` 和 `ANDROID_HOME` 指向本机的 JDK 与 Android SDK。

```powershell
gradle -p android assembleRelease lintRelease
./android/Sign-Xiyin.ps1
```

签名脚本会核对应用标识、启动项、名称、网站关联、签名和对齐，仅将验收通过的文件复制到 `android/dist`。脚本要求当前 Windows 账户能访问原签名材料。升级时先递增 [build.gradle](build.gradle) 的 `versionCode`，再更新 `versionName`。同一版本已有不同文件时，脚本会要求更换版本号。

## 签名与保管

独立版的密钥文件、公开证书和本机加密口令保存在 Windows 用户目录的 `.android/giftia-xiyin` 下。口令用 Windows 数据保护机制绑定当前用户。换电脑或重装系统前，需要在原账户仍能使用时做好另外的受保护备份。单独复制加密口令到另一台电脑通常无法使用。签名材料不得放入仓库、安装包或聊天记录。网站只使用证书的公开指纹。

若网站需要重建，请保留两个包名各自的指纹，确认 `/.well-known/assetlinks.json` 以 HTTPS 直接返回 200 和 `application/json`。安卓安装验证的具体步骤见 [Android 官方说明](https://developer.android.com/training/app-links/test-applinks)。
