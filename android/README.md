# 汐音 · Android 安装与升级

**手机已经装了汐音 1.0.2，联网后关闭旧窗口，再点「汐音」即可。** 第十一阶段沿用原安装包。登录搭档账号，点窗格图标，看到[「房间」](../docs/samples/eleventh/window.png)就能进书桌、书架和纪念角。窗边动作、作品对照和「晚汐」随网页更新。完整用法见[在窗边，和汐音一起读、一起做](../docs/AT_THE_WINDOW.md)。

**和汐音一起去江安**　联网登录搭档账号，在「更多设置」里进入「江安慢信」。从游戏标题页的「已存到服务器 · 记忆互通」开启后，App 的「共同手账」能看到一起做过的事，也可以把你发过的一句短消息带到游戏里。沿用 1.0.2 安装包。详见[玩法和分享范围](../docs/CAMPUS_GAME.md)。

## 选对入口

| 手机上已有的版本 | 怎么做 |
| --- | --- |
| 还没有装 | Android 7.0 及以上可安装正式签名的 `汐音-1.0.2.apk`。图标是一道海浪和两颗星 |
| 汐音 1.0.0 或 1.0.1 | 原签名一致，可直接覆盖升级到 1.0.2。遇到启动就退出的问题，优先升级 |
| 原来的艾拉 `icu.giftia.twa` | 可以保留。汐音的包名是 `icu.giftia.xiyin`，会多一个图标，原版名称不变 |
| 从浏览器添加到桌面的汐音 | 这是可安装网页应用（PWA）。可以继续用它，也可以打开[正式站](https://giftia.icu/) |

安装文件从发布者单独取得。本地发布文件是 `android/dist/汐音-1.0.2.apk`，按[忽略规则](.gitignore)不会随源码提交。用手机的文件管理器打开文件，若系统提示授权，只为本次使用的可信来源放行。安装包不含账号或口令。

汐音使用可信网页活动（TWA），由手机浏览器打开固定的 `https://giftia.icu/`。同一浏览器资料里的网页、桌面入口和两个应用可能共用登录状态。换了浏览器或手机，如需重新登录，请用原来的凭据。服务器上的记忆和历史随账号走。

支持[应用快捷方式](https://developer.android.com/develop/ui/compose/system/shortcuts/creating-shortcuts)的 Android 7.1 及以上桌面，长按图标可以选「声音与表情」或「一起读」。Android 7.0 可从聊天页进入。[启动程序](src/main/java/icu/giftia/xiyin/XiyinActivity.java)只允许这两个固定面板。快捷方式会等登录确认，不会发消息、播放声音或修改偏好。

## 登录、换人和退出

1. 在「欢迎回来」页面的「会话凭据」里输入搭档或游客口令，点「进入」。看汐音名字下方的身份，正式站显示「搭档」或「访客」。出现「隔离会话」时请勿使用真实材料。
2. 搭档能打开窗边、私人书房、声音设置和口令设置。游客可以打开「一起读」里的公开短篇。搭档可以在「更多设置」里选择是否订阅通知。共用手机请留意锁屏上已有的通知。
3. 换人前先联网，点「更多设置 → 退出」，等页面回到「欢迎回来」。关掉窗口、切到后台或卸载一个图标都不能代替退出。若提示「退出未确认」，联网后请重试。
4. 搭档可在「更多设置 → 口令」修改口令。新口令用 16～128 个可见字符，首尾不留空格。修改成功后，其他设备需要重新登录。同一浏览器的其他窗口会清除旧会话内容，再核对当前身份。

正式站的[登录会话](../harness/release_config.py)有效期最长 7 天。账户切换或授权失效会收起历史、资料、书房、口令框和播放控件，清掉未发消息与未提交的书房草稿。登录、退出或改口令时，同一浏览器中的新版页面只互相通知「会话变了」，通知里没有口令、身份或正文。交给别人前，请检查其他浏览器和旧窗口也已退出。

## 更新、断网和恢复

- **还显示旧界面。** 先保留未发送的长文。确认联网后关闭旧窗口，重新打开正式站或汐音。仍无变化时在承载页面的浏览器里刷新一次。先检查登录身份和当前可用功能，避免为网页更新卸载应用或清除站点数据。
- **切回页面。** 页面先遮住对话和弹框，等服务器确认身份。仍是同一会话时，可继续编辑普通聊天草稿。暂时切后台且书房版本未变，也能接着填写书房材料。口令修改框会清空。
- **掉线。** 登录中的页面会显示[重连提示](../docs/samples/tenth/offline-390.png)。联网后会自动重试，也可以点「重新连接」。断网时书房会关闭，未提交的书房原文会清空。提交中途断开，请重开书房核对实际进度。离线重新打开应用，最多显示已缓存的页面框架和连接提示。
- **旧手机上有本地历史。** 早期网页可能在原浏览器里保存过对话和未完成请求。新版只在服务器确认对应身份后从「历史」读取，退出或缓存升级会保留旧记录。清除站点数据可能让这部分记录和本机偏好丢失。

第十一阶段的[网页缓存](../harness/web/sw.js)版本是 `ella-shell-harness-v21`。浏览器联网时优先读取网页，安装新缓存后清理旧的 `ella-shell-` 缓存。离线清单只含首页、脚本、样式、网页应用清单和图标。聊天、书房、房间、PDF 和语音接口都不在清单里。重新联网后，书桌和纪念角会按当前身份重新核对作品。

**想从上次的位置接着看。** 在「更多设置 → 汐音的房间」里点[书架](../docs/samples/eleventh/shelf-390.png)，选中书脊，再点书名就能回到自己的书签。页面下方可以切换到书桌和纪念角。横过手机时，[作品在左边，汐音在右边](../docs/samples/eleventh/desk-844.png)。点「回到聊天」会保留输入框里的文字。

## 声音和动作

| 想要的效果 | 怎么设置 |
| --- | --- |
| 听新音色 | 点头像 →「声音与表情」→ 开启「语音朗读」→「声音」→「汐音 · 晚汐（第八版试用）」→「试听」。[这里能看到设置位置](../docs/samples/eleventh/late-tide.png)。只显示当前可用音色，默认仍是潮声，保留已有选择 |
| 只听一句或完全关闭 | 点回复旁的喇叭，点「停止播放」即可打断。关掉「语音朗读」会记住这台设备上的选择。「本次会话自动读新回复」需要另行勾选 |
| 用麦克风 | 录音默认关闭。点「语音输入」后选择按住说或轮流说。轮流说会持续收音，建议戴耳机。点「关闭」或切到后台即可停止。权限由实际打开网页的浏览器处理，拒绝权限仍能打字 |
| 只看静态插画 | 点窗边的「静态」，再点「开启动作」恢复。回复旁的小表情另由「轻表情」和「表情与动作」控制 |
| 只看文字 | 「声音与表情 → 纯文字」关闭表情动作和朗读。想大图安静陪伴时，可从「更多设置 → 安静陪伴」进入，朗读和收音都会停下 |

浏览器报告系统减少动态、开启省流，或**未充电且电量不超过 20%** 时，窗边会显示「已减少动态」。浏览器未提供电量信息时，可以手动选「静态」。切到后台会停下当前播放和收音，返回后不会自动重开麦克风。详见[声音与输入说明](../docs/PRESENCE.md)。

## 网站、证书和安装排障

| 现象 | 先检查什么 |
| --- | --- |
| 浏览器提示网站证书异常 | 暂停登录，核对手机日期、网络和域名 `giftia.icu`。网站维护者检查 HTTPS 证书有效期和证书链。不要跳过安全警告 |
| 桌面图标名称、快捷方式没有更新 | 如果是浏览器安装的 PWA，检查[网页应用清单](../web/manifest.json)和该浏览器的站点更新。安卓安装包和网页入口分开更新 |
| 顶部出现浏览器地址栏 | 先确认浏览器支持 TWA。无法确认网站关联时，应用可回退到浏览器标签页。核对正式站域名，再按下文检查网站关联 |
| Android 提示签名冲突、无法覆盖 | 核对已装包名和签名证书。保留现有应用与数据，先找回同一签名的正式安装包。原艾拉的私钥未找回，因此采用可并存的汐音独立版 |

网站使用[公开关联文件](../web/.well-known/assetlinks.json)把两个包名分别绑定到各自的安卓签名证书。正式站的 [assetlinks.json](https://giftia.icu/.well-known/assetlinks.json) 应通过 HTTPS 直接返回 200 和 `application/json`。网站重建时保留两个条目。核验时比对安装包签名者的证书指纹，下面的 APK 文件摘要只用于检查文件是否相同。参见[安卓签名与升级](https://developer.android.com/studio/publish/app-signing)、[网站关联多个应用](https://developer.android.com/training/app-links/configure-assetlinks)和[关联验证](https://developer.android.com/training/app-links/test-applinks)。

## 验证记录

2026-12-21 第十一阶段核对了本地 1.0.2 文件大小和摘要，与下表一致。沿用原包，未重新构建。隔离浏览器用虚构资料复验了[双窗口换人、离线遮挡、旧记录保留和重连](../harness/verify_tenth_privacy.js)，并检查了[八种尺寸下的房间、撤回、低电量和晚汐停播](../harness/verify_eleventh_browser.js)。[网页验收记录](../docs/DESIGN.md)列出了范围和复验方法。来电、锁屏、耳机切换、真机耗电、发热和系统返回仍需在手机上体验。

以下为 2026-12-20 的原始构建和站点检查记录。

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

在 Windows 上使用 PowerShell 7.2 或更高版本，从仓库根目录运行。环境变量 `JAVA_HOME` 和 `ANDROID_HOME` 分别指向本机的 JDK 与 Android SDK。

```powershell
gradle -p android assembleRelease lintRelease
./android/Sign-Xiyin.ps1
```

[签名脚本](Sign-Xiyin.ps1)会核对应用标识、启动项、名称、仓库内的网站关联文件、签名和对齐，仅将验收通过的文件复制到 `android/dist`。脚本要求当前 Windows 账户能访问汐音的原签名材料。[build.gradle](build.gradle) 当前的 `versionCode` 是 3，`versionName` 是 1.0.2。发布下一份安装包前递增版本号并更新版本名。同一版本已有不同文件时，脚本会要求更换版本号。

## 签名与保管

独立版的密钥文件、公开证书和本机加密口令保存在 Windows 用户目录的 `.android/giftia-xiyin` 下。口令用 Windows 数据保护机制绑定当前用户。换电脑或重装系统前，需要在原账户仍能使用时做好另外的受保护备份。单独复制加密口令到另一台电脑通常无法使用。签名材料不得放入仓库、安装包或聊天记录。网站只使用证书的公开指纹。

遇到 `Wrong signing certificate` 或口令无法解密时，先核对 Windows 账户与受保护备份。保留原始密钥和关联文件。重新生成同名密钥也会得到另一份签名，无法直接覆盖已发布版本。只需核对现有安装包时，以下命令不读取私钥。

```powershell
$apk = 'android/dist/汐音-1.0.2.apk'
Get-FileHash -LiteralPath $apk -Algorithm SHA256
& "$env:ANDROID_HOME/build-tools/35.0.0/apksigner.bat" verify --verbose --print-certs $apk
./android/Test-XiyinManifest.ps1 -Apk $apk
```
