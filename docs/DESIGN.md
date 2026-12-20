# 界面与插画记录

## 窗边的书房

搭档点标题栏的窗格图标才展开窗边。小屏把人物放在右侧，左边留给书签和稿纸，聊天输入框始终独立。桌面宽屏沿用同一组物件。选中[书签](samples/xiyin-window.png)会打开[真实原页](samples/xiyin-page.png)。截图使用隔离会话和内置短篇。

人物由项目内绘制的矢量图层组成。眼睛、坐姿、嘴形、发带和衣领可以分别变化。海风、花信、夜航三套配色只影响当前浏览器。低电量、省流、系统减少动态、纯文字和手动静态可停用动作。关掉窗边不会更改生活进度。

[同场景试样](../harness/room_study.py)比较这张立绘与简化三维模型的加载和动作成本。三维模型只用于开发对照。结果与设备限制见[第七阶段记录](PHASE_7_RESULTS.md#presence)。

## 原有主画面

主画面取自一次读书被轻轻打断的瞬间。窗外是海，手里是一本还没读完的书。深青色来自发带和书封，浅色聊天气泡和夜间模式分别沿用海面与车厢阴影。插画是界面意象，不会被系统写成一次真实出行。

- [静态插画原稿](samples/isla-original.png)使用 ChatGPT 内置 image_gen 生成，原始尺寸 1024 × 1536。使用标准 WebP 编码器压缩为 [344 KB 的网页文件](../harness/web/isla-0659c342.webp)。人物大图和小头像共用这个文件，使用 CSS 设定可见范围。图标沿用项目 07 标志。
- [页面](../harness/web/index.html)和[样式](../harness/web/chat.css)在宽屏保留插画。窄屏只在登录时展示大图，进入聊天后给文字和操作留出空间。书架、语音、资料、历史和口令都用现有会话。移动端的弹窗可以滚动。
- [网页逻辑](../harness/web/chat.js)保留原有分页和滚动位置。切换视角清除草稿、书签和朗读。书架只取项目内置的原创正文，节选须主动确认发送。「潮声」的网页外壳缓存版本为 `ella-shell-harness-v13`，沿用用户的开关和设备音色选择。带摘要的插画由浏览器缓存，其他接口和语音不加入离线缓存。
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
