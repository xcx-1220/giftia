# 窗边插画制作记录

[原稿](samples/xiyin-window-original.png) · [手机预览](samples/twelfth/conversation-390.png) · [桌面预览](samples/twelfth/after-1366.png) · [界面与插画记录](DESIGN.md)

汐音的角色参照来自项目[原有主画面](samples/isla-original.png)。使用 ChatGPT 内置图像生成工具 image_gen 绘制并局部修改。定稿采用侧头捧书的姿势，保留双手和书的相对位置，缩短领结，衬衫前幅只留柔和的布料阴影。

## 第十二阶段 · 手指还夹在那一页

2026 年 12 月 22 日。保留同一张原画，补画书挡住的窄幅衬衫、袖缝、发梢、封边、纸页和一根能弯曲的食指。正式画面里，汐音可以**把书放低、书脊靠住桌面，身体稍微往前**。她的手仍在书上。这一版没有把整本书平放，也没有补画被挡住的躯干和完整手臂。

| 她在读第一页 | 「汐音？」 | 「嗯？」答完继续读 | 「想在这儿多待一会儿。你刚才在想什么呀？」 |
| --- | --- | --- | --- |
| ![低头看纸面](samples/twelfth/reading.png) | ![目光先转过来，左边的食指夹住页角](samples/twelfth/marked.png) | ![手指松开，接着看同一个落点](samples/twelfth/resumed.png) | ![书封压低，书脊抵住桌面，肩颈前倾](samples/twelfth/supported.png) |

上面是同一段虚构对话中的四个时刻，书签一直在《小舟认路》第一页。也可以看[手机聊天页](samples/twelfth/conversation-390.png)、[静态](samples/twelfth/quiet-390.png)、[花信](samples/twelfth/supported-spring.png)和[夜航](samples/twelfth/supported-night.png)。对话和画面只用来重放动作，截图里的两句回复由测试脚本提供。

### 为什么书会在这里停住

1. **先看过来。** [房间](../harness/web/room.js)把当前活动、材料和页码交给[动作控制](../harness/web/window-motion.js)。只有确实在读这页，才临时保留刚才的视线位置。这次两段回放中，瞳孔分别早于头颈 198、166 毫秒移动。第一句答完后，瞳孔回到同一行的原坐标。换页、换活动、撤回或关闭画面都会丢弃旧落点。
2. **把手指夹到页角。** 以画面左侧手指的根部为起点，先转动近侧指节。用逆向运动学求其余两段的转角，也就是先给定纸页上指尖要到的位置，再按指节长度计算它们怎样弯曲。前一张纸盖住指尖，后一张留在它后面。正翻到半途时，先让散页落到较近的一侧，避免手指穿过还在移动的纸。
3. **聊得久一点。** 同一页在 18 秒内连续收到两次新回复、单次回复达到 72 个 UTF-16 代码单元，或本站音频在这次抬眼期间累计播放超过约 4.8 秒，都会给这次动作多留一点时间。代码单元是网页统计文本长度的单位，一个常用汉字占一个单位，部分生僻字占两个。这里用长度和实际播放时长安排节拍，不分析谈话内容，不据此记录新的兴趣或心情。
4. **有了承托再靠近。** 先扣住纸页，再沿书脊下端的支点放低书封。原画宽高各 1,254 个单位，支点在 (730, 1158)。纸张、包边、书签和夹着的作品小样随同一个位置变化。投影按 32° 的余弦曲线压低，最大约为原高度的 15.2%。左右封底略微展开，接触阴影加深。肩颈随后前倾，袖口和肘部保持原位。手离开时次序相反。中间再叫她，会沿现有姿态折回。
5. **随时收住。** 朗读以正在播放的音频位置带动嘴形。停止、切换或撤回会释放上一段的波形。手动静态、系统减少动态、低电量、省流、阅读弹框盖住画面或页面转入后台，都会停止动作并收回临时图层。原图加载失败时，聊天、停止播放和书房入口仍可用。

[页面回放](samples/twelfth/checks.json)在书封移动、指尖已夹入的时间里记录了 88 次轮廓位置变化。指甲与页角的外接矩形都相交，封底没有越过桌面基线。折回时再次打断也维持接触。这个检查能发现明显的脱离或越界，细微遮挡仍需看图。

### 手、纸页和桌面的三维对照

为确认还能把书往下放多少，另做了一个[三维关节试样](../harness/verify_twelfth_pose.js)。它只画书、桌面、腕部和两侧各一根食指。纸面和关节都有厚度，正面与侧面由同一组顶点投影。书脊在桌面上，正面相机略微俯视。书的尺寸按原画的可见边缘估计，单位沿用原画的坐标，不能换算成本人的身高或指长。

| [捧住书](samples/twelfth/pose-22.png) | [放低书封](samples/twelfth/pose-35.png) |
| --- | --- |
| ![双手搭住书角，正面与侧面](samples/twelfth/pose-22.png) | ![保留指节长度，让书脊离开竖直方向](samples/twelfth/pose-35.png) |
| [改变握法](samples/twelfth/pose-58.png) | [平放试验](samples/twelfth/pose-90.png) |
| ![手腕旋转到页边上方](samples/twelfth/pose-58.png) | ![若仍用原握法，指节会穿过桌面](samples/twelfth/pose-90.png) |

书脊偏离竖直方向 22° 和 35° 时，顶部投影分别落在纵坐标 865.75、910.71，接近分层插画里的 868 和 912。三维试样到第二个姿势时，腕部正面投影移动了 21.4 个单位。**这个对照支持把动作限制在原画能遮住的范围内。** 平放到 90° 时，原握法会让手指进入桌面 7 个单位。换握后可以避免这处冲突，但腕部的正面位移达到 260.38 个单位，需要重新画出手臂、衣袖和身体。

试样沿整段弧线检查 241 个角度，每段指骨取 25 个位置检查与书的距离。改握路径上，书脊接触桌面，指腹接触纸页，各段长度保持不变，未检出穿入。检验只涵盖这些几何体和采样点。插画的书封仍靠手绘轮廓和局部关节表现，不能直接套用三维试样的碰撞结论。

**素材取舍。** 现有分层插画有汐音的原脸、发丝、衣袖和指节位置，适合保留侧头捧书的构图。Live2D 需要能分开驱动的原画和参数，仓库没有这套角色模型、分层源文件和对应授权记录。本轮没有接入外部运行库，也没有这条路线的帧率。三维小样能帮助找出遮挡问题，离可以替换当前汐音的完整模型仍缺原画背面、身体、表情、手部和衣料。撑脸、拨头发、趴桌、起身、拿杯子和走到书架暂时保留原坐姿。窗外天气、衣着选择和安静陪伴继续可用。

### 第十二阶段的同场景对照

| 原画静态 | 第十一阶段 | 第十二阶段 |
| --- | --- | --- |
| [![静态大图](samples/twelfth/still-390.png)](samples/twelfth/still-1366.png) | [![上一版捧书](samples/twelfth/before-390.png)](samples/twelfth/before-1366.png) | [![这一版放低书封](samples/twelfth/after-390.png)](samples/twelfth/after-1366.png) |

点横幅看同一场景的桌面版。与上面那段完整对话分开，这组样本固定为同一页上两次短答，核对连续回应能否自然放低书。每种视口依次运行旧、新、新、旧四轮，使用独立的 Edge 浏览器环境，停用网页离线缓存。每轮观察约 5.1 秒，再切静态观察 750 毫秒。所有截图在计时段之外拍摄。

| 视口与版本 | 页面开始至窗格可用 | 点窗格至人物可动 | 动作脚本合计 | 单次动作脚本第 95 百分位 |
| --- | --- | --- | --- | --- |
| 390 × 844 · 第十一阶段 | 65.1～73.3 毫秒 | 16.4～20 毫秒 | 37.7～41.6 毫秒 | 0.4 毫秒 |
| 390 × 844 · 第十二阶段 | 58.7～61.4 毫秒 | 15.2～15.6 毫秒 | 50.1～53.6 毫秒 | 0.5～0.6 毫秒 |
| 1366 × 850 · 第十一阶段 | 84.8～109.6 毫秒 | 22.8～65.2 毫秒 | 37.2～40.8 毫秒 | 0.4 毫秒 |
| 1366 × 850 · 第十二阶段 | 75.7～80.1 毫秒 | 19.1～19.4 毫秒 | 50.6～52.8 毫秒 | 0.5 毫秒 |

第 95 百分位表示 95% 的样本用时没有超过该值。这版脚本多做了指节、纸面和阴影的计算。全站网页文本逐个用 gzip 压缩后，从 123,077 增至 134,563 字节，增加 11,486 字节。插画复用原文件。[逐轮结果](samples/twelfth/cost.json)显示八次浏览器帧间隔第 95 百分位都是 16.8 毫秒。旧版先跑的两个首轮分别出现 3 次和 5 次超过 50 毫秒的间隔，其余六轮没有。每次切静态后动作回调和样式动画都为零。

浏览器报告的脚本堆内存是网页脚本当时使用的空间。动作段结束时，旧版约 3.47～4.03 MB，新版约 3.60～3.89 MB，每 MB 按 100 万字节计。两组范围有重叠，采样没有强制清理内存。这是本机短时间的观察，首轮开销、浏览器调度和其他程序都会影响结果。不能据此判断哪一版启动更快，也不能推算手机显存、温度和电量。

再次用项目原有的[矢量试样](samples/twelfth/legacy-flat.png)和[立体半身试样](samples/twelfth/legacy-solid.png)比较同一镜头下的低头和回应。立体试样初始化 13.6 毫秒，每帧绘制 58 次、44,544 个三角形。四轮各 60 帧，调度间隔第 95 百分位均为 16.8 毫秒。两者的手和书沿用同一平面前景，不能用来比较放书，所以另做了上面的三维关节检查。

**复验。** 从项目根目录运行。依赖见[浏览器复验](DESIGN.md#浏览器复验)。`2f78d29` 中的网页仍为第十一阶段，归档只写到隔离目录。

```powershell
$lab = 'harness/.stage1/twelfth-20261222'
New-Item -ItemType Directory -Force -Path "$lab/base"
git archive --format=tar --output="$lab/phase11.tar" 2f78d29 harness/web
tar -xf "$lab/phase11.tar" -C "$lab/base"
python -B harness/verify_studio_12.py --sample
python -B harness/room_study.py --output "$lab/room-study.html"
node harness/verify_twelfth_pose.js
node harness/verify_twelfth_cost.js phone
node harness/verify_twelfth_cost.js desktop
```

## 第十一阶段的动作

2026 年 12 月 21 日。[在她的房间里](AT_THE_WINDOW.md#在她的房间里)，汐音仍坐在窗边的蓝色沙发上。沿用原画的脸、银白头发、两边的缎带、短领结、双手和深蓝书封。手机竖屏在书本下留出可以点按的空间，横屏把物件移到她身边。[房间样式](../harness/web/desk.css)负责布面书册、书脊、书签、花瓶和木框，[物件内容](../harness/web/desk.js)来自书房。新增物件没有增加人物图片的下载。

| 读到这里 | 搭档叫了一声 | 继续看刚才那行 |
| --- | --- | --- |
| ![汐音看着纸面](samples/eleventh/reading.png) | ![抬眼，手指扶住书封](samples/eleventh/here.png) | ![目光回到原处](samples/eleventh/same-line.png) |

这组图取自同一次隔离浏览器回放。虚构书房里，汐音读到《风从铅字盒里来》第 3 页。测试脚本发「汐音？」时，视线先转过来，头和肩跟上，左手指腹暂时扶住书封。回应结束后，指腹松开，眼睛回到同一页上的原坐标。整个过程没有翻到下一页，也没有额外的书房写入。

- **注视和停顿。** [动作控制](../harness/web/window-motion.js)为读书、落笔、排旋律、整理、找线色和解谜分别安排短暂的注视位置。读完一行会移回左边，解谜时会回看一处提示。桌面固定的作品可能和她正做的事不同。练习时只有项目、稿次和活动类型都相符，才让手指记住刚才的位置。网页不会把眼睛看过的地方写成阅读进度。
- **叫她时。** 目光离开纸面时，头颈计划晚 148 毫秒跟上。回到纸面时相隔约 109 毫秒，普通转头保留 65 毫秒。浏览器实际按显示更新的节拍绘制，两次回放测到瞳孔比头部先动 166 和 167 毫秒。试验逐次读取两组图层的位置，并且核对返回后的落点。换稿、换活动、关闭和进入后台都会放弃旧位置。
- **困倦时。** 书房写明正在休息且虚拟精力低于 0.45 时，她才可能[合眼歇一小会儿](samples/eleventh/drowsy.png)。眼皮、颈部、鬓发和耳环依次落下。一次约 3.2 到 5.1 秒，接到输入会打断。她坐在原来的位置，手仍然扶着书。宽屏里能看见桌上的茶杯和短暂的茶汽。茶杯和窗外天气是画面布景，不能据此声称她喝了茶或看到了真实天气。
- **安静时。** 阅读弹框盖住人物时，连同天气、呼吸、眨眼和场景过渡一起停止。合上弹框后继续使用同一份进度。布面书册和木框在切换地点时短暂淡入，平时没有动画循环。选「静态」、系统要求减少动态、浏览器报告省流或低电量时，各处都可用静态画面。

## 画面性能与方案比较

以下是第十一阶段的历史对照。当时沿用分层插画，保留低头、抬眼应声、翻页、短暂休息和跟着本站声音开口的动作。原图没有被书挡住的躯干和手臂背面，放下书、拿起茶杯、起身和走动仍缺动作素材。

项目里没有可以直接驱动的汐音 Live2D 模型。Live2D 需要可独立活动的绘制部件和关节参数，本轮没有这一路的同角色实测。旧版[立体试样](samples/eleventh/legacy-bust.png)可以用浏览器绘制三维半身人物。它与同期矢量插画共用镜头，能做低头、听见叫声和继续读书的对照。旧版的脸型、手部和材质与现有原画相差较大，数据单列，不能据此推算当前人物完整三维化的速度。

**现用网页和上一版。** 在 Windows 的隔离 Edge 浏览器中，使用同一份虚构书房和相同的窗边图片。两种视口各按旧、新、新、旧交替运行四次。每轮用新建的浏览器会话，测试页只访问本机，停用网页离线缓存。点击窗格后记录人物开始接受动作的时间，再对翻页和阅读观察约 4.3 秒。[逐次结果](samples/eleventh/cost.json)里的第 95 百分位表示 95% 的样本用时没有超过这个数。

| 视口与版本 | 页面开始至窗格可用 | 点窗格至人物可动 | 这 4.3 秒内动作脚本合计 | 单次动作脚本第 95 百分位 |
| --- | --- | --- | --- | --- |
| 390 × 844 · 第十阶段 | 78.1～120.2 毫秒 | 19.2～75.4 毫秒 | 22.3～22.7 毫秒 | 0.4～0.6 毫秒 |
| 390 × 844 · 第十一阶段 | 99.3～108.5 毫秒 | 23.6～31.2 毫秒 | 30.4～33.4 毫秒 | 0.5～0.6 毫秒 |
| 1366 × 850 · 第十阶段 | 66.4～68.8 毫秒 | 15.7～20.3 毫秒 | 28.6～32.2 毫秒 | 0.6 毫秒 |
| 1366 × 850 · 第十一阶段 | 89.8～91.1 毫秒 | 16.9～17.6 毫秒 | 22.5～26.5 毫秒 | 0.4 毫秒 |

新增房间和作品比较有开销。全部网页脚本、样式和首页逐个用 gzip 压缩并相加，结果从 105,877 增至 123,077 字节，增加 17,200 字节。此处统一了文本换行，未计插画、接口数据和连接开销。窄屏这两次动作脚本都比旧版多用了一些时间。八次测量中，浏览器安排画面更新的间隔第 95 百分位均为 16.8 毫秒。最先运行的旧版窄屏出现 4 次超过 50 毫秒的间隔，其余七次都没有。

单独点「房间」后，到书桌已经存在且浏览器完成两次画面回调约 25.5～29.7 毫秒。这里没有等待淡入结束。切到「静态」后，每次再观察 950 毫秒，人物动作回调和场景样式动画都为零。旧试样另按平面、立体、立体、平面的顺序各测 60 帧，四轮更新间隔第 95 百分位均为 16.8 毫秒，立体试样初始化用时 14.8 毫秒。每帧包含 58 次绘制、44,544 个三角形。

这些数据只反映本机的浏览器调度和脚本开销。脚本时间没有包含显卡绘制、全部样式计算和显示器呈现，样本量也有限。真实手机的发热、耗电、弱网加载和长时间稳定性仍需实际体验。

**复验方法。** 从项目根目录用 PowerShell 执行，需要现有 Python 环境、Git、tar、Node.js、Playwright CLI 和 Edge。基准提交 `b39f7b1` 记录了第十一阶段计划，网页代码仍为上一版。[浏览器试验](../harness/verify_eleventh_browser_cost.js)从隔离目录加载基准归档和[同场景试样](../harness/room_study.py)，不会切换工作分支。

```powershell
$lab = 'harness/.stage1/eleventh-20261221'
New-Item -ItemType Directory -Force -Path "$lab/base"
git archive --format=tar --output="$lab/phase10.tar" b39f7b1 harness/web
tar -xf "$lab/phase10.tar" -C "$lab/base"
python -B harness/verify_studio_11.py --sample
python -B harness/room_study.py --output "$lab/room-study.html"
node harness/verify_eleventh_browser.js
node harness/verify_eleventh_browser_cost.js
```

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
