# 界面与插画记录

## 窗边的书房

点标题栏的窗格图标，搭档就能看到汐音最近在忙什么。[手机横幅](samples/eighth/room-390.png)把她留在右侧，左边优先显示小项目。书签和手稿同时出现时，各用一个短按钮，方便单手打开。[桌面侧栏](samples/eighth/room-1366.png)把入口放在画面下方，保留书名、页码和稿次。没有进展时只留「去书房」。再点一次窗格就能收起，不影响书房进度。

### 小项目与接力

从窗边的项目卡可以直接进入[这一份手稿的经历](samples/eighth/project.png)。在「一起读 → 汐音的书房」里能看到[其他愿意分享的小项目](samples/eighth/projects.png)。每一步带有日期，引用可以打开对应的原页。字谜把谜底和原页分开折叠。书签和手稿仍分别指向[读过的那一页](samples/xiyin-page.png)和保存的版本。

- 项目开放接力时点「我也接一句」，写一行 1 至 80 个字，勾选「只留在这个项目里，允许汐音接着写」后再点「留下这句」。页面不会替你发到聊天里。撤回会一并移除由这句引出的后续进展。
- 单个项目可以暂时停下。列表顶上的「暂停探索」会让所有小项目暂时收起，恢复后能再看到已有进展。若在聊天里暂停过日常、阅读或小项目，还需要在聊天里恢复对应活动。
- 移除项目需展开说明并再次确认。该项目和接句无法恢复，原材料、独立手稿和其他项目保留。添加材料时会说明允许用于本站的小项目，用写作模型另行授权。

[窗边](../harness/web/room.js)只从 `/api/web/room` 取可用的入口和场景状态，打开书房时再读 `/api/web/studio`。每次修改都带上刚看到的版本。页面切到后台后，入口和标题会清空，书房内容先遮住。回来时先核对身份和版本。仍是同一份书房时，可以接着写没提交的句子。换身份、断网、另一端修改或提交版本失效时，会清掉旧页面上的私有内容。关掉书房会丢弃未提交的书房草稿。

### 安静陪伴

点窗边左上角的状态，或从「更多设置 → 安静陪伴」进入。这里留一幅画、设备的日期和时钟、汐音最近的活动。[手机竖屏](samples/eighth/quiet-390.png)把时间放在她上方，[桌面横屏](samples/eighth/quiet-1366.png)留在窗的一侧。进入时停止朗读、关闭麦克风，隐藏聊天和材料名。点「回到聊天」或按 Esc 返回，保留输入框里原有的文字，不会自动重新收音。

支持文档画中画的桌面浏览器还会显示「小窗」。这个功能能把一小部分网页放进单独的[悬浮窗口](samples/eighth/floating.png)。小窗只带插画、时间和简短状态，没有聊天、书房入口或录音控件。主页面进入后台后，动态停下，书名和项目物件都不继续显示。退出陪伴或切换身份会关闭小窗。没有这项浏览器功能时，仍可在原页面使用安静陪伴。

### 画面怎样变化

[书房活动](../giftia/projects.py)决定她刚做过什么、哪些物件可以露出来。纸笔、叶片、票根、谜题书签分别对应故事小稿、摘句册、观察札记和字谜。没有可见项目时不会凭空放一件上去。读书时视线在页间移动，想事情时偶尔望向窗外。写下几行后，便笺会显出笔迹。休息时能在宽幅画面里看到茶汽。指尖的光和页角一起变，头、肩和手指保留原画的姿势。目前还没有整套转头、握笔写字和伸懒腰的动作。

「声音与表情」里可以固定衣着。没有既有选择时默认「让汐音自己选」，按书房的时段和季节搭配。默认春天飘花、夏天有萤火、秋天落叶、冬天飘雪，也可以自己选晴空、细雨、轻雪。日照来自书房的时间，钟面来自设备，两者的时区可能不同。窗外是插画氛围，不读取位置或当地实况。

汐音捧着书，略微偏头看向你。衣领沿肩线落下，短领结和书页之间留出一小段米白布料。手机和桌面共用[一张方形原稿](samples/xiyin-window-original.png)，只改变取景范围。眼睛、嘴形、脸颊和发带使用原稿上的坐标定位。海风、花信和夜航共用同一张脸，切换配色时无需再下载人物。低电量、省流、[系统减少动态](samples/eighth/room-night.png)、纯文字和手动静态可停用动作。

展开后才请求 [335 KB 的插画](../harness/web/xiyin-window-8471cd39.webp)。加载失败时先显示原有主画面，恢复联网或重新展开会重试。[插画制作记录](WINDOW_ART.md)保留了提示词和导出参数。改图时需要同步核对[图层位置](../harness/web/index.html)、[取景范围](../harness/web/room.css)和[口型](../harness/web/room.js)。

### 浏览器复验

2026 年 12 月 21 日，在安装了 Node.js、Playwright CLI 和 Edge 的 Windows 电脑上从项目根目录运行 `node harness/verify_eighth_browser.js`。[这套检查](../harness/verify_eighth_browser.js)临时在本机打开一个随机端口，只提供固定网页资源和虚构状态。用独立浏览器会话检查 320、390、420、640、740、820、840、970、1024、1366、1920 像素宽下的聊天或陪伴布局。支持画中画的这台电脑通过了 75 项检查，包括相处习惯三档切换、原页、接力、撤回、暂停、移除、旧版本失效、换人、断网、语音和停止收音。检查会在 `output/playwright/eighth` 保存截图。本页第八阶段的示例均来自该隔离会话。实际手机的输入法、耗电和小窗支持情况还需要真机体验。

第七阶段的[手机横幅](samples/xiyin-window.png)和[桌面侧栏](samples/xiyin-window-desktop.png)保留作对照。当时另用临时 HTTPS 站点验证从 v16 到 v17 的缓存升级、会话保留、离线打开和重连。

[同场景试样](../harness/room_study.py)保留 v16 的矢量立绘和简化三维模型，供复现[第七阶段的测量](PHASE_7_RESULTS.md#presence)。这组数据只适用于当时的试样。

## 原有主画面

主画面取自一次读书被轻轻打断的瞬间。窗外是海，手里是一本还没读完的书。深青色来自发带和书封，浅色聊天气泡和夜间模式分别沿用海面与车厢阴影。插画是界面意象，不会被系统写成一次真实出行。

- [静态插画原稿](samples/isla-original.png)使用 ChatGPT 内置 image_gen 生成，原始尺寸 1024 × 1536。使用标准 WebP 编码器压缩为 [344 KB 的网页文件](../harness/web/isla-0659c342.webp)。顶部和消息旁的[小头像](../harness/web/xiyin-avatar-9a44addc.webp)从同一原稿导出为 256 × 384，减少小尺寸下的锯齿。图标沿用项目 07 标志。
- [页面](../harness/web/index.html)和[样式](../harness/web/chat.css)在宽屏保留插画。窄屏只在登录时展示大图，进入聊天后给文字和操作留出空间。书架、语音、资料、历史和口令都用现有会话。移动端的弹窗可以滚动。
- [网页逻辑](../harness/web/chat.js)保留原有分页和滚动位置。切换视角清除草稿、书签和朗读。短篇书架只取项目内置的原创正文，节选须主动确认发送。当前网页外壳的缓存版本为 `ella-shell-harness-v18`，沿用用户的开关和设备音色选择。带摘要的插画由浏览器缓存，其他接口和语音不加入离线缓存。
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
