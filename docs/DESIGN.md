# 界面与插画记录

[在窗边，和汐音一起读、一起做](AT_THE_WINDOW.md)按入口说明如何共读、留下选择、撤回、换声音和安静陪伴。下面记录页面如何使用书房返回的进度，以及如何在本机复验。

## 窗边的书房

点标题栏的窗格图标，搭档就能看到汐音最近在忙什么。[手机横幅](samples/eleventh/window.png)把她留在右侧，左边优先显示小项目。书签和手稿同时出现时，各用一个短按钮。[桌面侧栏](samples/eleventh/reading.png)把入口放在画面下方，保留书名、页码和稿次。没有进展时只留「去书房」。再点一次窗格就能收起，不影响书房进度。

### 第十二阶段的书桌与便笺

| 书桌上露出一角的问题 | 点进去翻看她写下的两句 | 回到顺读进度旁看翻页记录 |
| --- | --- | --- |
| ![布面笔记本和带有折角的便笺](samples/twelfth/desk-390.png) | ![问题、试稿和来源书名](samples/twelfth/question.png) | ![往后翻过一页、回头核对的记录](samples/twelfth/visits.png) |

书桌上原有的短笺讲的是一件作品怎样引出下一件。新便笺放的是一个还在琢磨的问题。[两张同时出现](samples/twelfth/pair-320.png)时并排摆，屏幕阅读器能念出完整的问题。只在服务器给出 `room.inquiry` 时露出便笺，打开房间不加载整份书房。

1. 点纸角后，[房间](../harness/web/room.js)请求当前的书房。页面重新核对版本、篇目标识和记录时间。收到同一本书上另一个问题时打开最新书房，避免把旧标题安到新便笺上。
2. [共读页面](../harness/web/together.js)只在每一份来源都可读、每个页码都在汐音的连续阅读范围内时展示这张便笺。原文入口从同一次请求找书名，标明「未放书签」或「在书签之后」。打开原页和返回便笺都不提交阅读进度。
3. [作品绘制](../harness/web/workshop.js)复用已有的谱面、织物和方格。可以手动听[八小节小曲](samples/twelfth/note-melody.png)，比对[实际线色](samples/twelfth/note-weave.png)，或用方向键和空格试填[只有行列提示的数织](samples/twelfth/note-nonogram.png)。这些尝试留在当前页面，不产生稿次或收听记录。没有可用的结构化小样时直接呈现文字，标题和试稿都按纯文本放进页面。

**三处进度之外的翻页。** [提前翻看的第三页](samples/twelfth/peek.png)不会覆盖连续读到的第一页。单篇许可 `reading.browse` 和翻看记录 `visits` 独立于三条进度。只有可切换的篇目才给授权入口，提交 `reading_browse` 时携带当前版本和布尔选择。暂停后隐藏记录，已有许可仍可单独撤回。撤回前说明哪些记录会消失，切换标签页或另一处更新后重新核对版本。

**从一段音乐回到对话。** [「聊聊这段」](samples/twelfth/first-bars.png)只跟在搭档主动试听的独立稿旁。前台播放完指定的整首或前四小节，全部音符已经结束，且下一次常规的会话更新核对了身份和书房版本，才会显示这个按钮。它不会单独发请求。自动化调用、节选、合稿、便笺、重名小曲、换稿、中断和失去前台都不能留下这个入口。播放完成只说明浏览器走完了这一段，无法知道扬声器是否打开或人有没有听见。

点按钮把书名、稿次、试听范围带回普通输入框。保留已有文字，遇到附件、待发请求、重复引文或字数超限时先提示。没有自动发送、播放上报或本地持久化。书房变化会移除尚未编辑的建议，保留旧草稿。搭档动笔之后按普通文字处理。

### 第十一阶段的房间

[![书桌宽屏预览](samples/eleventh/desk-1366.png)](AT_THE_WINDOW.md#在她的房间里)

点「房间」或「更多设置 → 汐音的房间」就能进来。视线仍然和窗边齐平。[手机竖屏](samples/eleventh/desk-390.png)将书本和双手留在上半屏，能点的物件放在下面。[横过手机](samples/eleventh/desk-844.png)和宽屏时，物件移到左侧，右侧留给人物。方向键、Home、End 可以切换地点。回到聊天保留输入框、滚动位置和原来窗边的开合状态。

[房间](../harness/web/desk.js)和[窗边](../harness/web/room.js)共用服务器核对过的 `/room` 返回值。只看一眼不用下载整份书房。点击物件才向 `/studio` 请求可看的材料与版本。界面只在收到作品后绘制小样，空画框里的灯塔是装饰。

| 位置 | 页面依据 | 点进去能看到什么 |
| --- | --- | --- |
| 书桌 | 桌上的作品、手稿或书签。下方短笺取自最近的 `trail` 记录 | 封面打开对应作品。短笺直达[兴趣的来路](samples/eleventh/interest.png)，可以跨项目翻回引出这次尝试的那一稿。没有成稿的想法只显示文字 |
| [书架](samples/eleventh/shelf-390.png) | `shelf` 中最多四本仍允许看的书，各有两个人的独立页码 | 点书脊后，再点书名打开自己的书签。没有书签时从第一页开始看。原文、未读页的笔记和试填都不在书架上 |
| [纪念角](samples/eleventh/frame-390.png) | `keepsake` 记录作品、独立稿号和一起选定的日期 | 书架的[纪念册](samples/eleventh/folio.png)和木框打开同一稿。只在存在有效展示时出现纪念册。框内显示实际旋律片段、线色或谜题提示 |

**分开几种选择。** 她收藏哪稿、你在桌上固定哪稿、两个人试出的合稿和纪念角各有自己的依据。纪念角只接收她愿意展示的独立稿。你从她给出的 `keepsakeOffer` 里再选一件后，页面才提交作品、稿号、当前版本和允许展示的决定。换一件之前会列出要收起的作品。关闭整个角落会收回展示，恢复后需要重新选。定稿开关只控制以后是否允许她自己重做，不撤销桌面或纪念角。具体来源见[兴趣与作品](INTERESTS.md)。

**撤回和过期。** 打开房间、翻看作品、播放和对照都不提交进度。操作成功后，当前窗口清空旧引用，同源的其他窗口只收到一次变更通知，不带人名、作品名、身份或版本。优先使用浏览器跨标签页消息通道，不支持时借用一次本地存储变更通知。其他设备根据服务端版本重新核对。迟到的旧请求不能复原书名、缩图或作品按钮。切后台、断网、换人都会清掉房间的作品，返回后要先确认登录和当前版本。房间本身暂时不可用时，重试和原有书房入口仍在。

### 同一篇文字，三处进度

[共读界面](../harness/web/together.js)把搭档明确标记的位置、汐音已读的位置和最近一次交流分成[三条进度](samples/tenth/life-progress.png)。页码可以跳转。正文每次只排当前页，保留原段落。长篇里超过搭档书签的笔记、手稿和页边线索先折叠。手机竖屏保留页码栏，[横屏](samples/tenth/life-read-landscape.png)把篇名和页码排在同一行，给原文留出位置。粘贴的文字按字符计数，扩展汉字算一个，超长时提示分篇并保留原文供修改。

只有明确点「我读到这里」或确认回退、清空，页面才向书房提交个人进度。双方读过同一页后，页尾根据可用题目列出[不同读法](samples/tenth/life-talk-angles.png)。已经聊过就显示[实际留下的交流](samples/tenth/life-talk.png)，标出从聊天里留下的条目。她后来回看过的记录也留在原页。掠过后文、打开窗边、页面刷新和动效都不算读完或聊过。

暂停共读后收起交流，原文和已有书签仍可翻看。移除材料、放下、清空、回退、撤回先说明影响范围，再显式确认。长篇存档暂时无法核对时，书房单独显示[停止写入提示](samples/tenth/read-only.png)，清除上次显示的列表，保留「重新打开书房」以便修复后重读。

### 小项目与接力

从窗边的项目卡可以直接进入[这一份手稿的经历](samples/eighth/project.png)。在「一起读 → 汐音的书房」里能看到[其他愿意分享的小项目](samples/eighth/projects.png)。每一步带有日期，引用可以打开对应的原页。字谜把谜底和原页分开折叠。书签和手稿仍分别指向[读过的那一页](samples/xiyin-page.png)和保存的版本。

- 项目开放接力时点「我也接一句」，写一行 1 至 80 个字，勾选「只留在这个项目里，允许汐音接着写」后再点「留下这句」。页面不会替你发到聊天里。撤回会一并移除由这句引出的后续进展。
- 单个项目可以暂时停下。列表顶上的「暂停探索」会让所有小项目暂时收起，恢复后能再看到已有进展。若在聊天里暂停过日常、阅读或小项目，还需要在聊天里恢复对应活动。
- 移除项目需展开说明并再次确认。该项目和接句无法恢复，依赖它的后续练习也会失效。原材料、独立手稿和无关项目保留。添加材料时会说明允许用于本站的小项目，用写作模型另行授权。

[窗边](../harness/web/room.js)从 `/api/web/room` 取当前允许展示的入口、场景状态和至多一件桌上作品，打开书房时再读 `/api/web/studio`。每次修改都带上刚看到的版本。页面切到后台后，入口、标题和桌上的样稿会清空，书房内容先遮住。回来时先核对身份和版本。仍是同一份书房时，可以接着写没提交的句子。换身份、断网、另一端修改或提交版本失效时，会清掉书房旧视图。关掉书房会丢弃未提交的书房草稿。

聊天页进入后台、从浏览历史返回或[网络中断](samples/tenth/offline-390.png)时，先遮住时间线、资料和所有弹框，停止播放、收音，清空改口令的输入框。只有当前前台请求从 `/api/web/state` 拿到同一会话，才恢复原有的普通聊天草稿和可用焦点。旧请求晚到也不能覆盖已经切换的会话。登录页无需解锁。

登录、退出和更换口令成功后，[网页](../harness/web/chat.js)会用浏览器的同源消息通道通知其他页面。消息只有固定的 `changed`。不支持消息通道时，浏览器临时写入并移除同一标记来触发跨页存储事件。两种方式都不可用时，页面仍会定时检查身份，并在返回前台时重新验证。接到通知或发现授权失效会立即清空原会话内容。旧版浏览器已有的本地记录保留，只有与服务器返回的旧记录标识相符时才在「历史」中显示。

网页只在读取和修改书房时发送 `X-Studio-Format: pages-v1`，请求每篇正文只传一份。收到 `pages-v1` 后，页面按顺序拼回段落供纯文本阅读，只用汐音已读的页面生成笔记来源。旧版服务器照常返回全文和原页，也能直接打开。离线缓存只保存网页外壳，书房正文与书签仍需联网读取。

### 小曲、织纹和数织

进入「一起读 → 汐音的书房」，在[汐音的小项目](samples/ninth/projects.png)里翻看她的尝试。只有想法时可以看缘由，等她做出第一稿，才会出现作品和「留在桌上」。点项目里的「来自……」能回到引发这次尝试的项目，页面会标出当时那一步。某一稿借用了更早试过的做法，也能从那一稿的记录回看出处。

| 作品 | 可以怎样看 |
|---|---|
| [小曲](samples/ninth/melody.png) | 旋律图从左向右读，位置越高音越高，长度表示时值。「看音符」列出各小节的音名和时长。点「试听」才会响，切稿、关闭书房或进入后台就停下。试听和朗读不会同时播放。 |
| [织纹](samples/ninth/weave.png) | 每个格子使用那一稿的实际线色。点「和初稿比」能并排看两块样布。图里的《松绿的镜面》保留了对称，把连续五格同色的长段从四处减到零处。 |
| [数织](samples/ninth/nonogram.png) | 根据行列中的数字填色，数字表示一段连续的色格，两段之间至少空一格。可以涂格、标 ×、撤销、重新填，也可以用方向键选格，按空格或回车操作。满足一行或一列时对应数字会划掉。点「对照原图」才画出答案。 |

[作品页面](../harness/web/workshop.js)直接使用稿件中的音符、色格和题目。小曲用浏览器自带的音频功能合成，数织在本机逐行逐列核对，试填不会提交或写入设备存储。窗边只展示小段旋律图、织纹小样或数织空格与提示。请在书房里看完整作品。

**自己又改了一稿。** 只有已经做出作品的重做记录才给「对照」入口。页面从 `reprise` 读取她当时参考的稿号和保留的位置。比如[第三稿来自第二稿，保留第七小节](samples/eleventh/reprise-2.png)。可以改为初稿对第三稿，也可以换小节。两份旋律图共用音高范围。「听前四小节」只安排前半段的音符，「试听这节」只安排所选小节。切换片段、切稿、关闭和退到后台都释放播放队列。织纹和数织可以标示保留行和实际改动。数织只比较行列提示，试填答案仍由读者决定是否展开。

「汐音收藏」标明她自己选的稿子。搭档可以把另一稿「留在桌上」，之后可以「换到桌上」或「从桌上收起」。桌上只留一件，点开会直接翻到选中的稿次。换稿不会改变她自己的收藏或她正在做的事。「暂停练习」暂时收起这三类作品。若练习仍在暂停，可以在对话里恢复日常和学习，并在「汐音的取舍与读书习惯」中检查是否允许「用于聊天和改稿」。

### 两个人试的那一稿

只有项目允许共同创作时才出现「一起试试」。在[这一稿](samples/tenth/measure.png)里选一个小节或一行，勾选同意再提交。换位置、换稿和进入对照都会取消上一次勾选。提交后先显示选中的稿号、位置和等待期限。有公开试稿时才展示原稿和合稿，另有一份心意时单独折叠。暂停项目后仍能撤回，普通项目列表不会显示暂停期间的合稿。

对照直接取两件作品的内容。桌面宽度足够就把两版并排放，窄屏依次显示小曲或数织，织纹仍并排。手机和桌面使用同一份保存记录。

| 作品 | 可以核对什么 |
| --- | --- |
| [两行音符以后](samples/tenth/life-bars-desktop.png) | 两版采用共同的音高范围。按小节核对音高、起点、时长和力度。搭档留下的第 3 小节与实际改动的第 5 小节均可单独试听。汐音最后选了[另一个版本](samples/tenth/life-favorite-desktop.png) |
| [松绿的镜面](samples/tenth/life-colors.png) | 逐格比较实际线色。第 1 行保留，4 格改色，两块样布各标出 4 处。她另做的[心意](samples/tenth/life-keepsake.png)只在展开后显示 |
| [从第五列猜](samples/tenth/life-puzzle-desktop.png) | 只核对行列提示。第二行和第三列的提示有变，试填时不显示答案 |

窗边只放一张小样。图钉仍指向搭档选定的原稿。没有固定原稿时，近期公开的合稿或心意也可能出现在书上。点开时先核对书房版本，版本改变就回到最新项目，避免把旧入口指向一份新稿。

### 安静陪伴

点窗边左上角的状态，或从「更多设置 → 安静陪伴」进入。这里留一幅画、设备的日期和时钟、汐音最近的活动。[手机竖屏](samples/eighth/quiet-390.png)把时间放在她上方，[桌面横屏](samples/eighth/quiet-1366.png)留在窗的一侧。进入时停止朗读、关闭麦克风，隐藏聊天和材料名。点「回到聊天」或按 Esc 返回，保留输入框里原有的文字，不会自动重新收音。

支持文档画中画的桌面浏览器还会显示「小窗」。这个功能能把一小部分网页放进单独的[悬浮窗口](samples/ninth/floating.png)。小窗只带插画、时间和简短状态，跟随主页面的动作和静态开关。聊天、书房入口、作品样稿、收音控件和应用脚本都留在主页面。主页面进入后台后，动态停下，书名和项目物件都不继续显示。退出陪伴或切换身份会关闭小窗。没有这项浏览器功能时，仍可在原页面使用安静陪伴。

### 画面怎样变化

[书房活动](../giftia/projects.py)和[最近的练习](../giftia/hobbies.py)决定她刚做过什么、哪些物件可以露出来。纸笔、叶片、票根、谜题书签分别对应故事小稿、摘句册、观察札记和字谜。她翻开有书签的一页时，双手的食指会先后松开、扶住书封。视线沿着纸面移动。有新稿且正在写东西时，便笺会显出笔迹。休息时能在宽幅画面里看到茶汽。再次读到同一个进度，页面不会反复翻书或添字。

| 低头看这一页 | 听见搭档叫她 | 回到原处 |
|---|---|---|
| ![目光沿着书页移动](samples/eleventh/reading.png) | ![抬眼回应，指腹仍压着书页](samples/eleventh/here.png) | ![落回刚才那一行](samples/eleventh/same-line.png) |

上面是同一次虚构会话的三个时刻。发送消息后，汐音先把注意力转过来，等待稍久会移开视线想一想，回复时按当下的表情点头、抬眼或偏头。她刚读到哪里，只在当前书页留一个临时的视线落点。稿件或活动换过，旧落点就作废。休息时精力很低才可能[合眼打盹](samples/eleventh/drowsy.png)。收到输入可以随时醒来。交流本身不会增加阅读页数。

[动作控制](../harness/web/window-motion.js)沿用原来的侧头捧书姿势。头部绕颈部小幅转动，眼睑沿眼角起落，瞳孔在眼眶内移动。眉梢、眼神、停顿和回到书页的速度跟随这次回复。比如[害羞时侧开视线](samples/tenth/shy.png)，接着[短暂回望](samples/tenth/return-glance.png)，[安静回应](samples/tenth/quiet.png)则更早收住。页面只使用这次送达的表情和动作，没有从聊天文字另猜情绪。

肩颈、衣领和短领结一起轻微起落。左右发束各分两段，发梢和耳环在转头后稍晚落下。第十二阶段把手指从书封移到[夹住纸页的位置](samples/twelfth/marked.png)。多聊一会儿，书脊抵住桌面，[书封降低，身体前倾](samples/twelfth/supported.png)。画面保留了双手托书的坐姿，还没有平放整本书、转身或拿笔的全身动作。[窗边制作记录](WINDOW_ART.md)列出关节、时间和退回静态的条件。

「声音与表情」里可以固定衣着。没有既有选择时默认「让汐音自己选」，按书房的时段和季节搭配。默认春天飘花、夏天有萤火、秋天落叶、冬天飘雪，也可以自己选晴空、细雨、轻雪。日照来自书房的时间，钟面来自设备，两者的时区可能不同。窗外是插画氛围，不读取位置或当地实况。

汐音捧着书，略微偏头看向你。衣领沿肩线落下，短领结和书页之间留出一小段米白布料。手机和桌面共用[一张方形原稿](samples/xiyin-window-original.png)，只改变取景范围。眼睛、嘴形、脸颊和发带使用原稿上的坐标定位。海风、花信和夜航共用同一张脸，切换配色时无需再下载人物。低电量、省流、[系统减少动态](samples/eighth/room-night.png)、纯文字和手动静态可停用动作。

展开后才请求 [335 KB 的插画](../harness/web/xiyin-window-8471cd39.webp)。加载失败时先显示原有主画面，恢复联网或重新展开会重试。[插画制作记录](WINDOW_ART.md)保留了提示词和导出参数。改图时需要同步核对[图层位置](../harness/web/index.html)、[取景范围](../harness/web/room.css)和[各关节的坐标](../harness/web/window-motion.js)。

### 声音和口型

点头像打开「声音与表情」。默认仍是潮声，先前选过涟漪、汐语、[轻澜](samples/ninth/voice-sixth.png)、[浅夏](samples/tenth/voice-seventh.png)或设备声音也会保留选择。服务端开放第八版时，可以切到[晚汐](samples/eleventh/late-tide.png)，点「试听」再决定是否勾选本次会话自动朗读。朗读和语音输入分别控制。打开窗边、查看作品或试听都不需要麦克风或摄像头。

[朗读时](samples/tenth/speaking.png)，画面跟随浏览器实际播放的位置。本站声音用已播放完的 10 毫秒片段和前面 30 毫秒的音量、波形变化，估计张口、收口和嘴角宽度。这个方法只能近似说话节奏，无法逐字还原发音时的唇形。静音、暂停或停止时嘴会合上，设备自带的声音没有可用波形时不模拟口型。中途切成静态再开启动作，可以从正在播放的位置接上，无需重新合成。

第九版候选「轻汀」只在服务开放时出现。和晚汐、浅夏、轻澜一样，每次正式朗读都有独立的播放编号，同一句再次播放也会换号。点停止、关闭朗读或明确说「停一下」时，浏览器立即停下并通知服务器停止这个编号的后续合成。切换音色依旧用原编号和原音色中止。若只是短暂插话，再说「继续」或明确的短附和，会沿用原来的进度。识别不确定或疑似扬声器回声时保留手动继续。普通试听和自然播完不会发送中止请求。

分句使用同一个播放器。真正开始播放后才取下一段，最多提前取一段。上一段结束就从这一刻计算停顿，利用空隙准备下一段。短暂换气不重复播报读屏提示，等待超过 900 毫秒再提示正在准备声音。嘴形只接收已经开始播放的片段。停止时解除回调、清掉计时器、取消请求、释放音频地址。条目更正或撤回会清除旧片段和进度，服务撤下选中声音时取消自动朗读。

### 浏览器复验

2026 年 12 月 22 日，第十二阶段。用 Windows 上隔离的 Edge 访问本机回环端口。场景取自虚构书房，消息和网页接口由回放脚本提供，停用网页离线缓存。录音输入由页面内的音频流代替，声音输出接到不外放的静音流。以下命令从仓库根目录执行，需项目的 Python 环境、Node.js、Playwright CLI 与 Edge。

同一版网页通过[543 项检查](samples/twelfth/checks.json)。其中窗边与书房 59 项，听曲和草稿 17 项，声音 32 项。下方六套既有用例 435 项也已重新通过。三维关节和[八轮画面开销](WINDOW_ART.md#第十二阶段的同场景对照)单列。

| 命令 | 复验内容 |
| --- | --- |
| [`python -B harness/verify_studio_12.py --sample`](../harness/verify_studio_12.py) | 重建已获许可、提前翻看、回查、撤回和三种手艺的书房样本 |
| [`node harness/verify_twelfth_browser.js`](../harness/verify_twelfth_browser.js) | 书页、指节、动作反向、三套衣着、低电量、省流、减少动态、手机两倍放大、强制颜色、键盘、迟到响应、两页同时撤回和角色变化 |
| [`python -B harness/verify_studio_11.py --sample`](../harness/verify_studio_11.py) | 准备同一首曲子的多个真实稿次，供试听脚本使用 |
| [`node harness/verify_twelfth_music.js`](../harness/verify_twelfth_music.js) | 手动完整试听和四小节试听、旧草稿、失焦、中断、过期、主动发送的边界和撤回 |
| [`node harness/verify_twelfth_playback.js`](../harness/verify_twelfth_playback.js) | 假定第九版可用，单播放器分句衔接、口型、插话、麦克风权限、网页关闭声音、跨页撤销和断网恢复 |
| [`node harness/verify_twelfth_pose.js`](../harness/verify_twelfth_pose.js) | 三维书本、指节和桌面的几何关系。结果页位于 `output/playwright/twelfth-pose/pose.html`，加 `--geometry` 只运行数值检查 |

**播放和取消。** 用采样率 24 kHz 的单声道测试音，指定两段间隔 355 毫秒。上一段结束后 3 毫秒，浏览器已能播放下一段。两次事件间实际间隔 365 毫秒。点击停止后，同一次点击处理就暂停播放器。两次时间戳取整到毫秒后相同，扬声器和耳机的实际延迟未知。等待超过 900 毫秒与短暂停顿分别验证。

旧称呼停用或依据撤回时，浏览器在常规前台刷新中读到新的 `historyRevision`，即本次可用历史的版本。即便每条回复的编号和文字完全相同，也会停播、合嘴、清理预取和播放进度。单独检查了另一页提交停用旧称呼、仅历史版本变化、换气时已提前准备好下一段、旧页面迟到返回。保留的是这台设备刚发送、尚未播过的新请求。关掉朗读再打开，也不会补播关闭期间的消息。

**屏幕与声音的边界。** 使用 320 × 568、390 × 844、568 × 320、844 × 390、683 × 425、768 × 768、1366 × 850 等布局，检查按钮中心能否点到、页面能否返回、书签是否保持和原文入口是否还有效。[横屏书桌](samples/twelfth/desk-844.png)把操作移到人物左侧。两倍放大另用浏览器的手势缩放功能核对。这里没有真实触摸屏、整机耗电、扬声器或识别准确率的测量，也没有把人工测试音当成候选音色的自然度证据。

### 第十一阶段的浏览器复验

2026 年 12 月 21 日在本机 Edge 使用独立浏览器会话和临时端口，沿用正式网页的内容安全策略。以下命令从项目根目录运行，需要 Node.js、`playwright-cli`、Edge 和项目的 Python 环境。页面只连接本机，接口数据来自临时合成会话。第十一阶段的截图库在 `output/playwright/eleventh`，公开样例在 [samples/eleventh](samples/eleventh/)。

| 命令 | 这次通过的检查 |
| --- | --- |
| [`node harness/verify_eighth_browser.js`](../harness/verify_eighth_browser.js) | 75 项，含项目接力、暂停、恢复、安静陪伴和早期声音偏好 |
| [`node harness/verify_ninth_browser.js`](../harness/verify_ninth_browser.js) | 71 项，含旧版小曲、织纹和数织、桌面小窗、静态、省流和第六版打断 |
| [`node harness/verify_tenth_browser.js`](../harness/verify_tenth_browser.js) | 96 项，含按页传输、纯文本与旧版回退、60,000 字和扩展汉字、回退书签、撤回交流和共创、试听实际小节、存档异常、低电量、用户切换和第七版打断 |
| [`node harness/verify_tenth_privacy.js`](../harness/verify_tenth_privacy.js) | 29 项，含同一浏览器内两页同时登录与退出、口令更新、旧版记录隔离、断网和恢复、键盘选区、迟到的响应、跨页中止试听和备用通知方式 |
| [`python -B harness/verify_living.py --sample`](../harness/verify_living.py) | 生成独立书房的三组进度和作品，供下一条命令重放 |
| [`node harness/verify_tenth_samples.js`](../harness/verify_tenth_samples.js) | 63 项，按上一条命令的原始返回数据检查页面、触屏操作、两稿差异和未完成状态，拒绝写入 |
| [`python -B harness/verify_studio_11.py --sample`](../harness/verify_studio_11.py) | 生成独立书房的五组进度，涵盖摆上前后、固定、收回和一年后的重做 |
| [`node harness/verify_eleventh_browser.js`](../harness/verify_eleventh_browser.js) | 本次 101 项，含八种尺寸、四处稿号核对、重做来源、兴趣跨项目、书签、撤回、换搭档、房间报错、后台与低电量、视线和晚汐打断 |

[房间试验](samples/eleventh/checks.json)使用 320 × 568、390 × 844、844 × 390、768 × 768、820 × 1180、1024 × 768、1366 × 850、1920 × 1080 八种视口，每种都检查[书桌](samples/eleventh/desk-320.png)、[书架](samples/eleventh/shelf-320.png)和[纪念角](samples/eleventh/frame-320.png)的屏幕边界、按钮中心是否可点、眼睛是否被挡。对同一个初稿，聊天窗边、房间书桌、书架纪念册和纪念角都打开了同一份作品。两页同时打开时故意延迟旧请求，先在另一页收起纪念，旧请求没有复原它，页面保留[空画框](samples/eleventh/empty-frame.png)。离线恢复及换人另测。

页面试验只允许七次预期的模拟写入，其中六次分别为收起、摆上、关闭、开启、停下重做和恢复重做。最后一次切断房间脚本、样式和人物插画的加载，仍能在普通书房里收回展示。另将登录从一位搭档切换到另一位搭档，确认空书架不会继承前一个账号的纪念册、输入草稿或题名，最后再换成游客。真实的存档读写由书房端的独立测试核对。

六套页面用例本次合计通过 435 项检查。播放用[晚汐公开样音](samples/xiyin-wanxi.wav)在本机静音流内完成，[计时口径](PRESENCE.md#性能和复验)不包含网络或实体设备。另见[画面性能与方案比较](WINDOW_ART.md#画面性能与方案比较)。这些结果无法代替真实手机和长期相处。

第十阶段主脚本使用合成麦克风信号、静音输出和[浅夏公开试听](samples/xiyin-qianxia.wav)。两段之间指定停顿 175 毫秒，三次回放实测分别为 182、188、183 毫秒。另用一段在 500 毫秒起音、1,500 毫秒结束的测试波形，口型在播放器的 512～514 毫秒打开，1,551～1,554 毫秒合上。暂停、静音、换声、收起和中止均单独检查。这个测量只涉及浏览器播放位置，不含线上合成时间和扬声器、耳机延迟。截图中的回复与独立试听样本分别用于检查聊天布局和口型。

浏览器窗口覆盖 320、390、420、820 和 1366 像素宽度。书房另在 320、390 竖屏和 740 × 360 横屏模拟触摸。换人时检查未发消息、未提交原文、打开的页、进行中的模拟录音和迟到的书房响应。合成记录的日期包括 2027 年 4 月。真机的触摸手感、耗电、实际听感以及长期相处仍要单独体验。

### 第九阶段当时的复验记录

从项目根目录运行 `node harness/verify_ninth_browser.js`。2026 年 12 月 21 日在本机 Edge 通过了[第九阶段的 71 项检查](../harness/verify_ninth_browser.js)。脚本用临时端口、本地页面、正式页面相同的内容安全策略和独立浏览器会话，截图存到 `output/playwright/ninth`。它检查了 320、390、420、1366 像素宽的布局和 340 × 460 的实际悬浮小窗，也检查了低电量、省流、静态、后台、换人、过期版本、撤回、两稿对照、暂停和收起。

检查使用合成麦克风信号和静音输出，解码[轻澜试听样本](samples/xiyin-qinglan.wav)。一次回放中，测试接口指定两段间隔 55 毫秒，浏览器实测 61 毫秒。还验证了限流重试、停止预取、继续播放、音乐与朗读互斥。这个数值只描述本机分段衔接，不含线上合成等待。截图中的消息由测试脚本给出，口型使用独立试听样本。录音、台词和画面均未取自真实账号。

《松绿的镜面》《两行音符以后》《从第五列猜》的截图使用隔离书房第 96 个模拟日的实际返回数据。截图中的 2027 年 3 月为模拟日期。真实手机的触控、耗电、听感以及悬浮窗口支持情况仍需真机体验。

2026 年 12 月 21 日，在安装了 Node.js、Playwright CLI 和 Edge 的 Windows 电脑上从项目根目录运行 `node harness/verify_eighth_browser.js`。[这套检查](../harness/verify_eighth_browser.js)临时在本机打开一个随机端口，只提供固定网页资源和虚构状态。用独立浏览器会话检查 320、390、420、640、740、820、840、970、1024、1366、1920 像素宽下的聊天或陪伴布局。支持画中画的这台电脑通过了 75 项检查，包括相处习惯三档切换、原页、接力、撤回、暂停、移除、旧版本失效、换人、断网、语音和停止收音。检查会在 `output/playwright/eighth` 保存截图。本页第八阶段的示例均来自该隔离会话。实际手机的输入法、耗电和小窗支持情况还需要真机体验。

第七阶段的[手机横幅](samples/xiyin-window.png)和[桌面侧栏](samples/xiyin-window-desktop.png)保留作对照。当时另用临时 HTTPS 站点验证从 v16 到 v17 的缓存升级、会话保留、离线打开和重连。

[同场景试样](../harness/room_study.py)保留 v16 的矢量立绘和简化三维模型，供复现[第七阶段的测量](PHASE_7_RESULTS.md#presence)。这组数据只适用于当时的试样。

## 原有主画面

主画面取自一次读书被轻轻打断的瞬间。窗外是海，手里是一本还没读完的书。深青色来自发带和书封，浅色聊天气泡和夜间模式分别沿用海面与车厢阴影。插画是界面意象，不会被系统写成一次真实出行。

- [静态插画原稿](samples/isla-original.png)使用 ChatGPT 内置 image_gen 生成，原始尺寸 1024 × 1536。使用标准 WebP 编码器压缩为 [344 KB 的网页文件](../harness/web/isla-0659c342.webp)。顶部和消息旁的[小头像](../harness/web/xiyin-avatar-9a44addc.webp)从同一原稿导出为 256 × 384，减少小尺寸下的锯齿。图标沿用项目 07 标志。
- [页面](../harness/web/index.html)和[样式](../harness/web/chat.css)在宽屏保留插画。窄屏只在登录时展示大图，进入聊天后给文字和操作留出空间。书架、语音、资料、历史和口令都用现有会话。移动端的弹窗可以滚动。
- [网页逻辑](../harness/web/chat.js)保留原有分页和滚动位置。切换身份清除当前页面的草稿、书签显示和朗读。短篇书架只取项目内置的原创正文，节选须主动确认发送。当前网页外壳的缓存版本为 `ella-shell-harness-v21`，沿用用户的开关和设备音色选择。带摘要的插画由浏览器缓存，其他接口和语音不加入离线缓存。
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
