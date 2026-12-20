# 汐音 · Android

独立安装版的应用名和桌面名称都是「汐音」。1.0.2 的包名为 `icu.giftia.xiyin`，版本号为 3，最低支持 Android 7.0。图标是一道海浪和两颗星。应用使用可信网页活动（TWA），由支持这一功能的浏览器打开 [giftia.icu](https://giftia.icu)。登录后沿用网站上的账号、记忆和历史。网页更新会同步到应用。

原版 `icu.giftia.twa` 的签名材料未找回，因此另建了独立安装版，保留旧版的网站关联。两个包可以并存。即使手机还保留旧版，打开汐音时也可能要用原来的口令登录。直接安装这份 APK 不会给原版改名。[安卓签名及升级规则](https://developer.android.com/studio/publish/app-signing) · [网站关联多个应用](https://developer.android.com/training/app-links/configure-assetlinks)

## 安装和验收

第七阶段沿用 1.0.2 的包名、签名和网页入口。已经安装汐音的搭档联网后重新打开应用即可。网页缓存更新到 v16 后，顶部可打开「窗边」，输入区可选择「语音输入」。浏览器不支持录音或拒绝权限时可以继续打字。麦克风权限由实际打开网页的浏览器处理。本站转写的范围、退出方法和[语音说明](../docs/PRESENCE.md)与网页版相同。

本次在隔离站点验证了升级后会话、离线外壳、重连和快捷入口，也检查了手机宽度的页面。真机请留意耳机切换、系统返回、来电、锁屏和省电状态。切到后台应停止录音和播放，回到应用后由你决定是否重新打开。这些仍需在手机上体验。

将本地 `android/dist/汐音-1.0.2.apk` 传到手机，用文件管理器打开。旧版汐音可以直接覆盖升级，无需卸载或清空数据。只对你用来安装的来源授权。安装后点「汐音」，确认进入正式网站，再检查登录、历史、文件选择和声音开关。是否订阅通知由搭档决定。

1.0.1 沿用汐音 1.0.0 的签名，可直接升级。在支持[应用快捷方式](https://developer.android.com/develop/ui/compose/system/shortcuts/creating-shortcuts)的 Android 7.1 及以上桌面，长按图标可进入「声音与表情」或「一起读」。Android 7.0 可以点图标后从网页进入。两条路径都只打开正式站的固定面板，登录信息由站点验证。访客不能打开声音设置。快捷方式不会自动朗读、发消息或更改偏好。安装包不包含账号口令。

2026-12-20 的构建和站点检查结果如下。

| 项目 | 结果 |
|---|---|
| 发布包 | 592,230 字节，SHA-256 为 `55de0a16d878143053f3515348f115c846a82d7f0a371fedf1ec4b994299aee5` |
| 签名 | 仅一个签名者，Android SDK 的 apksigner 验证 v2、v3 签名，zipalign 对齐通过 |
| 关联 | 两个包的[公开证书指纹](../web/.well-known/assetlinks.json)均在[正式站](https://giftia.icu/.well-known/assetlinks.json)中，公网直接返回 JSON，已比对文件指纹。[Google 网站关联查询](https://developers.google.com/digital-asset-links/reference/rest/v1/assetlinks/check)对汐音返回 `linked=true` |
| 代码检查 | 发布构建成功，Lint 0 个错误。三项提示涉及明确指定启动项名称、构建插件有新版本，以及浏览器需要连接的通知服务。该服务使用 [AndroidX 的浏览器身份核对](https://developer.android.com/reference/androidx/browser/trusted/TrustedWebActivityService) |
| 快捷入口 | 核对最终安装包里两条动作的目标包与启动类。浏览器隔离回放覆盖登录前后、声音关闭、切换访客、保留草稿、v13 升 v14、离线重开和联网恢复 |
| 体验范围 | 在一台 Android 16 小米手机上从 1.0.1 保留数据升级，冷启动成功并进入 Chrome 承载的页面，未出现新的启动异常。未代用户登录、发送消息或验证通知和播放效果 |

## 1.0.2 启动修复

1.0.1 的真机崩溃栈在 `XiyinActivity` 启动时报告 `Component class p0.e does not exist`。对照同版 R8 构建映射，`p0.e` 是浏览器库的 `ManageDataLauncherActivity`。该库在启动时让 Android 启用或停用站点设置入口，旧包漏掉了这个组件的清单声明，系统因而抛出 `IllegalArgumentException`。

1.0.2 参照 [Google 的应用清单模板](https://github.com/GoogleChromeLabs/bubblewrap/blob/main/packages/core/template_project/app/src/main/AndroidManifest.xml#L84-L97)注册该组件，限制外部调用，并把管理地址指向本站。[打包清单检查](Test-XiyinManifest.ps1)在签名前检查编译后的 APK，已验证它能拦下 1.0.1 并放行 1.0.2。检查现有安装包时可在仓库根目录执行 `./android/Test-XiyinManifest.ps1 -Apk 'android/dist/汐音-1.0.2.apk'`。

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
