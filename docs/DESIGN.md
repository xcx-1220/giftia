# 界面与插画记录

## 窗边的书房

搭档点标题栏的窗格图标才展开窗边。[手机横幅](samples/xiyin-window.png)把汐音留在右侧，左边放书签和手稿。[桌面侧栏](samples/xiyin-window-desktop.png)把进度放在画面下方。点书签可以翻到[她读过的那一页](samples/xiyin-page.png)，点手稿可以找到对应版本。截图使用隔离会话的示例数据。

汐音捧着书，略微偏头看向你。衣领沿肩线落下，短领结和书页之间留出一小段米白布料。手机和桌面共用[一张方形原稿](samples/xiyin-window-original.png)，只改变取景范围。眼睛、嘴形、脸颊和发带使用原稿上的坐标定位。海风、花信和夜航共用同一张脸，切换配色时无需再下载人物。低电量、省流、系统减少动态、纯文字和手动静态可停用动作。关闭窗边不会改变书房进度。

展开后才请求 [335 KB 的插画](../harness/web/xiyin-window-8471cd39.webp)。加载失败时先显示原有主画面，恢复联网或重新展开会重试。[插画制作记录](WINDOW_ART.md)保留了提示词和导出参数。改图时需要同步核对[图层位置](../harness/web/index.html)、[取景范围](../harness/web/room.css)和[口型](../harness/web/room.js)。

在 Windows Edge 的隔离会话中检查了手机、平板和桌面的取景、三套配色、静态开关和加载失败后的恢复。用合成材料点击两张进度卡，分别核对展开的原页和手稿。另用临时 HTTPS 站点验证从 v16 到 v17 的缓存升级、会话保留、离线打开和重连。真实手机上的显示和耗电仍待体验。

[同场景试样](../harness/room_study.py)保留 v16 的矢量立绘和简化三维模型，供复现[第七阶段的测量](PHASE_7_RESULTS.md#presence)。这组数据只适用于当时的试样。

## 原有主画面

主画面取自一次读书被轻轻打断的瞬间。窗外是海，手里是一本还没读完的书。深青色来自发带和书封，浅色聊天气泡和夜间模式分别沿用海面与车厢阴影。插画是界面意象，不会被系统写成一次真实出行。

- [静态插画原稿](samples/isla-original.png)使用 ChatGPT 内置 image_gen 生成，原始尺寸 1024 × 1536。使用标准 WebP 编码器压缩为 [344 KB 的网页文件](../harness/web/isla-0659c342.webp)。顶部和消息旁的[小头像](../harness/web/xiyin-avatar-9a44addc.webp)从同一原稿导出为 256 × 384，减少小尺寸下的锯齿。图标沿用项目 07 标志。
- [页面](../harness/web/index.html)和[样式](../harness/web/chat.css)在宽屏保留插画。窄屏只在登录时展示大图，进入聊天后给文字和操作留出空间。书架、语音、资料、历史和口令都用现有会话。移动端的弹窗可以滚动。
- [网页逻辑](../harness/web/chat.js)保留原有分页和滚动位置。切换视角清除草稿、书签和朗读。书架只取项目内置的原创正文，节选须主动确认发送。当前网页外壳的缓存版本为 `ella-shell-harness-v17`，沿用用户的开关和设备音色选择。带摘要的插画由浏览器缓存，其他接口和语音不加入离线缓存。
- 核验时使用 Windows Edge 和合成账号。检查了 320、360、390、740、980、1180、1280、1366 像素窗口及深浅色表现。先从 v7 更新到 v10，再独立从 v10 更新到 v11。后一次核对网页标题与安装清单中的新名字，验证旧会话保留、离线打开和重连。实际手机着色、网络加载、输入法和应用壳仍按真机体验记录。

[桌面界面](samples/xiyin-desktop.png)和[手机宽度界面](samples/xiyin-mobile.png)均为隔离浏览器中的合成对话。手机宽度截图展示了语音播放时的停止按钮。

## 静态插画的生成提示

以下保留初版制作时使用的原始提示，便于复核画面来源。名称只说明当时的设计稿。

```text
Use case: illustration-story
Asset type: Original static cover illustration for a private Chinese companion chat app. Tall portrait 2:3, full bleed finished art, absolutely no lettering, no UI.
Subject and moment: Isla, a reserved young adult female android who loves novels and pale tea, on the sunlit window seat of a near-future seaside train. She has just looked up from a small open teal clothbound novel, turning toward us with a shy, barely perceptible warm smile and soft, bright garnet-rose eyes. Fine luminous silver-white bangs and long airy hair tied into two low side tails with slender deep teal ribbons, a tiny ivory mechanical ear ornament with a single brass ring. Ivory long-sleeved blouse with a neat navy sailor-inspired collar and a narrow turquoise ribbon, modest and carefully drawn. Her relaxed hands support the open book. A white teacup, on the little wooden window table, catches a glint. No other characters.
Composition: intimate medium portrait from across the little table. Beautiful expressive face prominent, centered horizontally with eyes around 36 percent down the frame. Head fully in view, upper body, book and a subtle foreground of table visible. Design the central 63 percent width to work even in a very narrow crop. Large train window behind, sunlit turquoise bay, a delicate distant coastal town and cumulus clouds. Warm wind carries two or three tiny pale petals in slanting light. Lower fifth quieter, darker sea-blue shadows for later layout.
Style and mood: premium, extremely polished, hand-drawn Japanese animated feature key visual, crisp delicate colored linework, beautifully controlled cel shading, fine strands of silver hair rim-lit by golden early summer light, painterly background with soft atmospheric perspective, beautifully nuanced cool blue shadows and peach glints. Serene, nostalgic, specific and candid, the quiet second someone notices you. Strong teal, ocean blue, cloud ivory and a hint of rose. Anatomically natural hands, unforced posture. No type, logo, letters, frame, readable book text, watermarks, busy effects or synthetic 3D look.
```
