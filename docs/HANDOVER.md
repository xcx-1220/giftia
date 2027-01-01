# 汐音的运行与维护

[首页](../README.md) · [使用图解](AT_THE_WINDOW.md) · [这轮改了什么](PHASE_12_RESULTS.md) · [实验与失败样本](../harness/evaluation/twelfth/README.md) · [部署沿革](archive/README.md)

正常使用时，打开 [giftia.icu](https://giftia.icu/) 或原来的汐音 Android 1.0.2 即可。沿用账号、模型、朗读偏好和书房。没有需要手动执行的存档升级，也不需要把聊天记录交给维护者。

从「更多设置」进入[江安慢信或共同手账](CAMPUS_GAME.md)。互通默认关闭。游戏内发给汐音的消息也会留在 App 的普通聊天里。

## 搭档可以先处理的事

| 现象 | 先这样做 |
| --- | --- |
| 看不到游戏或共同手账 | 确认是搭档账号，联网关掉旧窗口再打开。到游戏标题页的「记忆互通」查看是否开启。离线版存档需要自己导出、导入。 |
| 看不到书房、房间或晚汐 | 确认是搭档账号，联网重新打开站点。顶部点头像可以检查「声音与表情」。游客只有自己的聊天和公开阅读内容。 |
| 切回页面，内容暂时被遮住 | 等待重新核对会话，或点「重新连接」。同一浏览器可能共用登录。借出设备前在线退出并确认回到「欢迎回来」。 |
| 纪念角是空的 | 先打开书桌，核对稿子是否仍在、双方是否都选择了展示。暂停后内容会收起。关闭纪念角再打开，需要重新选。可在书房的纪念册里收起已摆出的那件作品。 |
| 窗边画面没显示 | 先试试文本聊天和书房。检查网络和新版缓存。缺失人物或房间资源时仍可在书房里收回展示。 |
| 看不到新稿 | 她需要有材料、时间和允许的活动。检查是否搁下该篇、暂停练习或暂停探索。打开和刷新只查看进展。详见[书房](AT_THE_WINDOW.md)。 |
| 发送中断或书房提示状态已变 | 先重新打开，核对是否已经交付。对原消息用「重试回复」，书房重新查看目标页和稿次。长篇原文留好自己的副本。 |
| 声音突兀、读错或等待太久 | 先停止，切回潮声、本机中文或关掉「语音朗读」。切到安静陪伴也会停播停录。朗读无需打开麦克风。 |
| 看到别人的材料、撤回的内容再次出现，或提示长篇存档无法核对 | 停止在这台设备提交，记下时间、页面、操作顺序和版本。维护者先保留当前状态，按下文排查。不要清库、复制私人正文或发出口令。 |

## 维护者先核对哪一套程序

正式站运行《江安慢信》1.5《窗下有块地》 `1585b96dc1df`，保留已发布的 1.4 八周厨房 `e3222dc9ef00`。详见[两次上线记录](archive/records/2027-01-02-campus.md)。说明文档单独提交。

| 位置 | 用途 |
| --- | --- |
| `giftia-harness.service` | 唯一的正式对话服务。Harness `0.2.2-rc.3`，内部配置名 `isla-test`，正式站 `synthetic=false`。老名称为兼容保留。 |
| `/opt/giftia-harness/source` | 服务实际加载的程序。`harness/web` 是正式页面，`web` 下还提供清单和图标。`/opt/giftia-harness/r3-<提交前12位>` 是按版本保留的发布目录。 |
| `/var/lib/giftia-harness/release.json` | 当前运行路径和私有配置。只读取确实需要核对的字段。不要把整份清单或环境输出到日志。 |
| `/opt/giftia/config` | `settings.toml`、`persona.toml` 和同名 `.local.toml` 覆盖。保留 `/opt/giftia/.env`，发布默认不修改。 |
| `/opt/giftia/data/giftia.db` | 人物、记忆、日常、作品、共读与对话。不要同时启动第二个指向此库的实例。 |
| `/var/lib/giftia-harness` | `web.db` 保存网页任务等记录，`web-sessions.db` 保存会话，`web-revocations.db` 保存撤销记录。`campus.db` 保存独立的游戏进度、共同手账和便条关联。 |
| `/opt/giftia-harness/voice` | 各版声音独立目录。程序回退和切换默认声线都不需要替换已有模型。 |
| `/opt/giftia/data/releases/harness-r3-*` | 发布、换模型或轮换口令产生的不同恢复点。按本次记录与文件清单选择，不能只按目录时间。 |

### 日常检查只读即可

在正式主机上查看服务与磁盘，从站外核对网页及资源。以下命令不调用聊天模型，也不访问个人历史。

```sh
systemctl is-active giftia-harness.service cloudflared.service giftia-backup.timer
systemctl show giftia-harness.service -p ActiveState -p SubState -p NRestarts -p MemoryCurrent
systemctl list-timers giftia-backup.timer --all
df -h /opt/giftia/data /var/lib/giftia-harness
curl --fail --silent --show-error --max-time 12 https://giftia.icu/api/health
curl --fail --silent --show-error --max-time 12 https://giftia.icu/sw.js | grep '^const CACHE'
```

- 正式网页缓存名为 `ella-shell-harness-v23`。旧客户端可能需要联网后关掉站点窗口再重开。先查 `sw.js`、`desk.js`、`desk.css` 是否与程序版本一致，别先让人清浏览器存储。旧版独有的本机记录可能随清理丢失。
- 站外不可用时，可在主机用 `curl -fsS -H 'Host: giftia.icu' -H 'X-Forwarded-Proto: https' http://127.0.0.1:8111/api/health` 区分源站和外部连接问题。未登录请求 `/campus/`、`/api/web/campus`、`/api/web/room` 和 `/api/web/studio` 应返回 401。
- 健康接口正常只说明服务响应了。若网页打开但没有回复，分开看队列、上游模型、网络与会话。检查任务只需要统计 `web.db` 中 `jobs` 表状态为 `queued`、`running`、`committing` 的数量。不要复制正文或在真实搭档账号下发探测消息。
- 桌面能用而手机不能用时，先确认系统浏览器、站点关联、缓存与权限。通知已交给中转与手机真的显示是两个结果。签名与包名见 [Android 维护说明](../android/README.md)。

<a id="model"></a>

## 模型与声音可以分别换

[模型适配层](../giftia/inference.py)按接口能力选择协议、工具和写作方式。人物经历、稿件、来源核对和接话选择由本地程序负责。默认 `deepseek-flash`。本轮真实对照的另一种模型没有替换线上默认值。

在项目根目录，下面的 PowerShell 示例只解释目标配置，无需密钥，也不联网。使用安装了项目依赖的 Python 环境。

```powershell
$env:PYTHONPATH = (Get-Location).Path
'{"provider":"deepseek","model":"deepseek-flash"}' | python harness/switch_model.py --describe
```

1. 先用 [switch_model.py](../harness/switch_model.py) 的 `--describe` 检查目标地址、模型、协议、工具、写作和输入上限。直连聊天协议 `chat` 没有 Harness 工具。本机服务限制为允许的回环地址，不交给它云端密钥。接入兼容服务时先确认私人历史的使用范围，再提供该目标对应的 `history_route`。切换服务或模型后再查书房逐篇授权。
2. 确认要变更生产时才在相应发布目录内运行切换程序。通过受保护的标准输入提供配置和密钥。工具会向目标发一条合成预检，可能计费。它会等任务结束、保存个人覆盖与环境、验证有效配置并重启，异常时恢复。命令行、聊天与仓库中不填写凭证。恢复模型仅使用该次切换形成且含 `model-after.json` 的目录，配合 `--restore`。之后的配置有改动会拒绝覆盖。
3. 如需单独诊断中文接话，在 `persona.local.toml` **根层**设置 `spoken_preferences = false`，放在第一个节名之前。先在隔离实例核对，再安排空闲重启。恢复时删除这条个人覆盖或改为 `true`。已有的任务、原话、撤回、角色和第九阶段的基础接话逻辑仍生效。
4. 第九版「轻汀」使用 `r9`，能力字段 `voiceNinth`，本机选项 `xiyin-zh-r9`。潮声仍是默认。关闭朗读、安静陪伴、旧声线均保留。设 `GIFTIA_SPEECH_INPUT=0` 可关闭收音。见[声音专项](VOICE_R9.md)。

## 程序更新、回退和数据恢复

**先区分恢复程序、恢复模型配置和恢复数据库。** 回退网页或对话服务要保留最新消息、作品、口令和撤销记录。旧数据库只用于单独的故障恢复，先保护故障时刻仍可读取的资料。

1. 发布前从[正式部署记录目录](archive/records/)核对最后一次程序提交与发布包。一轮可能有后续文档提交，分支最新提交不一定是发布的程序。按该次记录确认恢复目录、`commit` 和 `files.json`。有过之后的更新时，先确认没有跨越多次版本或认证变更。
2. 已安装校园游戏的正式站用[增量发布工具](../harness/campus_update.py)。1.5 的 218 个运行文件包括新增的七个游戏文件。在新程序提交的独立目录验证、打包，发布前确认提交已推送原仓库。以下命令用于基于 1.5 的后续版本。重建 1.5 本身须使用[本次的基准](archive/records/2027-01-02-campus.md)。

```powershell
$base = '1585b96dc1dffc7bae47bd549fcacac16be4c54f'
$installed = '404b3e03930ed00ebd18671a275c69cd829e0c5e3960d43c5e0341e73367570a'
$candidate = git rev-parse HEAD
python -X utf8 harness/campus_update.py --pack "output/slowletter/update-$candidate" --base $base --base-sum $installed --commit $candidate
```

3. 核验线上程序和基准清单相符。在独立目录验证上传包、备份并部署。每次在发布前核对已有的 `campus.db` 与原来的四个数据库都有保护。首次安装用的 `campus_release.py` 仅适用于[历史首次安装](archive/records/2027-01-01-campus.md)，旧版 126 项打包器没有覆盖游戏。
4. [两次上线记录](archive/records/2027-01-02-campus.md)提供恢复点、适用前提和各自的回退命令。回退只恢复程序并保留最新数据库。1.4 无法游玩花圃，包含花圃记录的共同手账在旧版可能无法触发聊天回忆。恢复后复查健康、安装清单、访问限制和手账。
5. 回退程序不回滚数据库。第十一版不会执行新称呼和旧语音限制。发布工具检测到受保护的记录且目标程序不兼容时，会在第一次写入前拒绝回退。此时保留新版权限模块和全部现有数据库，优先切回旧声线、关闭相应功能或在隔离副本修复后重新发布。不要用旧版脚本绕过检查，也不要删掉状态或直接覆盖存档。

### 特别留意一次回退中的多次操作

旧程序会保留授权的最终状态。在同一次回退中撤销又重新授权**同一个模型和服务**，两次记录可能看起来完全相同。回到第十二版后，请复核这些篇目的写作授权、书签、交流和合稿。对无法核实的记录，按[书房说明](SHARED_LIFE.md)单独处理。升级前后都要尊重已经撤销的内容。

### 保留日常资料

第十版不理解兴趣轨迹、纪念角和第三稿。它只能展示能核对的部分。旧版删除材料或暂停活动后，重新升级也要尊重它的决定。先核对[跨版本演练](../harness/evaluation/twelfth/studio.json)和[旧稿与纪念](INTERESTS.md)，不要在旧程序中手工改写新字段。

### 保护数据

- 检查点的四份 SQLite 副本分别做只读 `PRAGMA quick_check`，结果应为 `ok`。它只能发现部分存储问题，还需在隔离副本上核对身份、消息、撤销与材料权限。恢复演练时禁止真实上游、推送和外发。
- 现有定时任务备份人物库，未覆盖 `campus.db`。对已有游戏库使用 SQLite 在线备份，核对绑定和手账可见性，在隔离副本验证还原。首次上线时该库尚不存在。
- 同机定时热备与发布检查点不能覆盖主机丢失。异地全量自动备份仍在[总计划 O2](ROADMAP.md#3-任务台账)中。迁移前另行纳入回忆录、封存、附件、私有配置、证书及签名资料，按各自权限保管，避免把它们放进 Git、公开目录或工单。
- 若服务报告长篇存档无法核对，保留现库和已有副本，先查当前程序是否支持该存档格式及绑定标识。不要为了消除提示替换数据库或抹掉一整份书架。恢复前要查清故障后新增的消息和撤销操作如何保留。
- 个人口令、搭档绑定、模型和应用签名互相独立。日常发布无需重置口令。现有登录异常先排查会话和缓存，切勿用轮换口令做连通性测试。

## 再次开始开发时

1. [第十二阶段的对照和重放说明](../harness/evaluation/twelfth/README.md)提供不消耗上游请求的检查。先选关联场景。重点看撤销、换人和失败未交付时是否还能说起那件事。
2. 修改人物时分开记录本地动作、能送给模型的依据、模型原话和最后交付的内容。修改书房先在第十版留一份合成存档，重放一次旧写、新写、回退、再升级。修改网页时一起核对资产清单、缓存、断网重连、游客和旧窗口。
3. 发布时补上相应目录的记录，用本次实际程序与恢复目录更新[文档首页](README.md)。请保留旧版失败样本和未经测试的范围，方便判断后来解决了什么。
