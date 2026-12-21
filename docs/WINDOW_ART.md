# 窗边插画制作记录

[原稿](samples/xiyin-window-original.png) · [手机预览](samples/xiyin-window.png) · [桌面预览](samples/xiyin-window-desktop.png) · [界面与插画记录](DESIGN.md)

汐音的角色参照来自项目[原有主画面](samples/isla-original.png)。使用 ChatGPT 内置图像生成工具 image_gen 绘制并局部修改。定稿采用侧头捧书的姿势，保留双手和书的相对位置，缩短领结，衬衫前幅只留柔和的布料阴影。

## 第十阶段的动作

2026 年 12 月 21 日。原稿和网页图片沿用原文件。手、书和肩膀的相对位置以原稿为准。[手机预览](samples/tenth/life-window.png)和[宽屏陪伴](samples/tenth/life-companion-desktop.png)共用同一个 1254 × 1254 的坐标系。

[网页图层](../harness/web/index.html)用 SVG 组织人物。SVG 是浏览器可以逐段绘制和移动的矢量图形。每个关节只移动遮罩选中的局部，底图、桌面、手肘和书封固定。眼睑、睫毛、口型、发丝、书页边缘和反光另画曲线。[动作控制](../harness/web/window-motion.js)让各部位在同一个时钟上衔接。

| 部位 | 动作与限制 |
| --- | --- |
| 目光、眉梢和头颈 | [视线先转过来](samples/tenth/curious.png)，颈部约晚 65 毫秒跟上。阅读时目光沿纸面短移，困倦时抬眼较慢。她[稍稍侧过脸](samples/tenth/shy.png)时，可以只把[目光收回来](samples/tenth/return-glance.png) |
| 发束和耳环 | 左右各有发根和发梢两个活动部分，末端跟随前一段转动并逐渐停下。耳环有自己的摆幅和反光。转动过程中收到新的回应，各关节从当前位置和速度接着走 |
| 肩、领口和短领结 | 双肘留在桌面。肩线、领结和胸针一起轻微抬起再落下。发带与胸前领结分开配色。一次起落约 2.5 至 4.3 秒，之间留出不等长的间隔。朗读时让已有的动作落下，在较长的分句停顿里再轻轻抬肩 |
| 手指和书页 | [翻到书签](samples/tenth/turn.png)时，食指的指根和下一节依次抬起，中指扶稳书封。另一边食指随后接住书页。纸面从书脊向外分成 26 段，逐段求角度和位置，书封挡住页底。翻页持续约 1.37 秒。纸上的线条只表示纹理，不写入材料原文 |
| 回应和停顿 | 说完一句话，嘴立即合上。[安静回应](samples/tenth/quiet.png)比温柔回应更早回到书里。停播和中断可以直接收住。手指重新扶稳书，回到[同一页](samples/tenth/settled.png)，不会凭空翻到下一页 |

书房的页码和稿次决定是否翻页或显出笔迹。轮询到同一项、换衣服、解除静态都不会重复记一次进展。姿势限于坐在窗边捧书，不包括放下书、拿笔、转身和行走。没有摄像头跟踪。口型跟随本站播放器中已播完的声音片段，近似音量和节奏，不能逐字还原发音。

点「静态」、选择「纯文字」、系统要求减少动态、浏览器报告省流或未充电且电量不超过 20% 时，页面会停止动作并复位。收起窗边、切到后台或离开可见区域也会停下。只剩轻微呼吸时会降低更新频率。支持悬浮小窗的浏览器使用同一组姿势，小窗不显示桌上作品或书名。

复验见[浏览器复验](DESIGN.md#浏览器复验)。涉及换装或改图时，先看海风、花信和夜航三种颜色，再核对发带边缘、领口和领结对齐、手指接触书封、书签避开指节，以及手机取景是否保留脸和输入框。

## 网页文件

使用标准 WebP 编码器 cwebp 1.5.0。文件名末尾采用文件 SHA-256 校验值的前八位，便于浏览器在内容更新后取到正确的图片。

| 用途 | 原稿 | 导出参数 | 文件 |
| --- | --- | --- | --- |
| 窗边 | 1254 × 1254 | `-m 6 -q 91 -sharp_yuv -metadata none` | [335342 字节](../harness/web/xiyin-window-8471cd39.webp) |
| 小头像 | 原有主画面 1024 × 1536 | `-m 6 -q 89 -sharp_yuv -resize 256 0 -metadata none` | [33656 字节](../harness/web/xiyin-avatar-9a44addc.webp) |

## 定稿使用的提示词

以下按生成顺序保留英文原文。前两步确定横幅和竖幅的构图。第三步以选定的横幅近景和竖幅为参照，合成适配两种取景的方形原稿。第四步只处理衣领和领结。

<details>
<summary>横幅构图</summary>

```text
Use case: illustration-story. Asset type: beautiful finished key visual for a wide in-app illustration. Input image 1 is the exact visual reference of the original fictional character Xiyin, her design, clothes and painterly style. Draw an entirely new, wide atmospheric illustration of the very same Xiyin in the same seaside reading nook, in a different pose and composition. This must be a LANDSCAPE 16:9 full-bleed artwork, absolutely no UI, no typography or iconography.
Compose for a 390x220 horizontal strip. One character seated at the RIGHT, center of her face near 72% of the image width and 40% of the height. Natural slender anime proportions matching the reference, head including hair about half the image HEIGHT, top of hair well inside frame, shoulders and part of an open book visible at bottom. Her upper body turns a little toward the left. Her face is very nearly frontal, dipping her chin gently, glancing up at us over her open dark teal clothbound book. A tender subtle shy smile with lips closed. Very delicate, softly luminous rose-amber eyes with elegant long upper lashes, light blush, silver-white hair with pale lavender shadows, airy wispy bangs, two low loose ponytails tied in rich dark teal ribbons, small ivory and gold mechanical ear detail, fine gold ring earring. Maintain the exact airy, natural face, small jaw, and expressiveness of the reference. Small face-framing flyaways, keep eyes and mouth visible. Ivory pleated blouse, thin ivory double stripe on deep navy sailor collar, slim teal cravat bow with gold pin. Hands naturally supporting a plain open book at the lower edge, can extend out of frame. No other characters.
An enchanting quiet moment right after sunset. The sea and distant little hillside harbor are softly blue beyond tall wood windows, delicate peach light on the horizon, a few gold reflections, one out of focus small warm brass reading lamp at the far left, dark teal ink-blue ambient shadows. Leave the LEFT 43% of the image calm, dark and atmospheric, gently out of focus, mostly window and deep blue sea for an interface to be layered later. Do not put an opaque panel there. Beautiful warm apricot rim light on silver strands and soft bounced light on her eyes and cheeks. Delicate hand-painted modern Japanese visual novel watercolor and fine clean linework, luminous detailed natural hair and fabric, lovely quiet color harmony, crisp eyes, intimate, cinematic and serene. Faithful to the reference, not chibi, no exaggerated eyes, no deformed anatomy, no flat vector graphics, no border, no text, no letters, no symbols, no watermark.
```

</details>

<details>
<summary>竖幅构图</summary>

```text
Use case: identity-preserve. Input image 1 is the finished horizontal illustration of Xiyin by the window, and the edit target. I need a tall VERTICAL 1:2 portrait composition of the very same painting for the full-height sidebar of a reading app. Reframe this exact same scene around Xiyin and extend it UP and DOWN beyond the edges of the original so that we can see the complete scene above her head and her book and hands. Preserve the character's face, head tilt, small closed smile, expression, rose eyes, ear accessory, ribbons and collar, open dark teal book, color and style as faithfully as possible. Keep original natural proportions and delicacy, soft amber rim lighting, rich painterly details and slender realistic anatomy.
New framing: The character's face is now centered horizontally, her head including hair is approximately 31% of the full image HEIGHT, with ample seascape and dark window frames ABOVE her head (at least 14% of height is open background). Both rose-brown eyes fully visible, serene glancing at the viewer from her book, near-frontal face. Include shoulders, flowing hair tied on both sides with teal ribbons, ivory pleated blouse with dark navy sailor collar and slim teal bow, elegant hands and an open blank-covered dark teal book in the lower third. A simple wooden tabletop below the book, with a small fine porcelain teacup to the side. Keep the mood of the dusky sunset blue sea far beyond the warm window, distant blurred coastal lights, beautiful soft sky. A faint warm reflected lamp glow. Near the top and bottom edges keep a little breathing room and darker values, no UI. The priority is a close match to the original face and hand-painted artwork in a beautiful new portrait framing. Tall 1:2 image filling the entire frame. Do not add text, letters, symbols, border or watermark. No other people.
```

</details>

<details>
<summary>侧头捧书与肩颈结构</summary>

```text
Use case: identity-preserve. EDIT an existing anime illustration with a very light touch. Image 1 is the approved closeup of Xiyin in exactly the pose and expression to keep. Image 2 is the extended vertical version of that same painting for context beyond the crop. Produce ONE high resolution square full-bleed illustration for both wide and tall crops, not a collage. Preserve image 1 faithfully in the upper right. Extend the natural scene as in image 2 to include hands and table below, and more sea and window space to the left.
Lock the exact charming head tilt from image 1, her particular angular little chin offset to the viewer's right, eyes on a diagonal with the eye on our left lower, turned slightly, smiling shyly up at us from her open book. Keep that exact face, natural face size relative to body, rose-amber eyes, bangs, tiny closed smile, blush, luminous loose strands, gold ear detail, two low teal hair ribbons, the same slight forward lean and both hands holding the book in the foreground. Do NOT straighten her head or square up her body. Keep the exact same moment. Match the delicate precise watercolor linework, colors and sunset rim lighting.
The only correction WITHIN the portrait is how the upper torso is constructed underneath the clothes. Keep her relaxed tilted reading gesture. Let the neck settle naturally into the slight slope of the shoulders. The navy double-striped sailor collar follows the shoulders evenly and lies flat, both sides meeting at a small teal ribbon with short ends and one tiny gold brooch at center front. Use opaque, soft, loose matte ivory fabric below: a very simple smoothly hanging blouse, broad and softly shaded under the collar, no shiny vertical ribbing, no tight lines, no row of buttons or busy pleats between the collar and book. Cream sleeves with soft folds natural at the elbows. Keep her teal clothbound book open high like image 1, just below the small bow, covering most of the torso. Keep the spine slightly to the left of the bow as in image 1 but near the midline of her torso. Natural, anatomically sound hands lightly curled around the two outside edges, four graceful separate fingers visible on each cover, thumbs behind. Supported elbows near a dark wood tabletop, warm small china cup at the bottom left near her elbow as in image 2.
Important SQUARE framing. Xiyin sits to the RIGHT. Center of eyes around x=72%, y=33%. Top of hair ~8% from top, chin at ~44% height, book starts near ~60%, table near ~90%. Show her head in full. Keep the beautiful evening cove, distant hillside town, still blue sea and luminous peach sunset visible through the dark wooden windows on the left 43%, a single small brass reading lamp in the upper left, subtle warm-lit curtain at far right, blue patterned chair. Natural uninterrupted painting, no text, no lettering, no icons, no watermarks or borders.
```

</details>

<details>
<summary>领口和短蝴蝶结</summary>

```text
Use case: identity-preserve. Edit this exact square painting with a tiny localized garment retouch, confined strictly to the center of her collar and bow below her chin and above the book. Do NOT redraw the scene or change the character, her expression, her tilted pose, or the framing. Keep the original painting intact everywhere else, including the open book, fingers, fabric, sleeves, colors, angle of the face, detailed hair, and background.
The ivory blouse is a buttoned-up, softly tailored cotton blouse worn UNDER the navy sailor collar. At present the V of the neckline is open too far down the neck. Gently CLOSE this gap by adding a little high folded ivory shirt collar at the natural base of her neck. Keep her neck and chin clearly defined. The dark navy sailor collar with two fine ivory trim lines lies neatly over her shoulders, meeting a little higher up at the center. Lift the little round gold brooch and make the existing teal bow a petite, relaxed butterfly bow with two short soft loops and VERY SHORT tails. The bow sits at the base of the neck. Both tails end fully ABOVE the book, separated from the highest book pages by a small clear band of smooth matte ivory fabric. No long ribbons, no shiny chest pleats, no added buttons on the blouse front. Very subtle natural shading with soft warm reflected light. Delicate, understated and faithful to this image. Preserve her exact sweet tilted smile, the same amber-rose eyes, gold ear piece, hair ribbons, navy collar, shoulders, the exact height of the book and the sunset. No zoom, no crop, no lettering, no new props.
```

</details>
