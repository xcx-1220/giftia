# 停更期间怎样照看汐音

[首页](../README.md) · [使用图解](AT_THE_WINDOW.md) · [这轮改了什么](PHASE_11_RESULTS.md) · [实验与失败样本](../harness/evaluation/eleventh/README.md) · [部署沿革](archive/README.md)

第十一阶段后暂停大规模开发。正常使用时，打开 [giftia.icu](https://giftia.icu/) 或原来的汐音 Android 1.0.2 即可。沿用账号、模型、朗读偏好和书房。没有需要手动执行的存档升级，也不需要把聊天记录交给维护者。

## 搭档可以先处理的事

| 现象 | 先这样做 |
| --- | --- |
| 看不到书房、房间或晚汐 | 确认是搭档账号，联网重新打开站点。顶部点头像可以检查「声音与表情」。游客只有自己的聊天和公开阅读内容。 |
| 切回页面，内容暂时被遮住 | 等待重新核对会话，或点「重新连接」。同一浏览器可能共用登录。借出设备前在线退出并确认回到「欢迎回来」。 |
| 纪念角是空的 | 先打开书桌，核对稿子是否仍在、双方是否都选择了展示。暂停后内容会收起。关闭纪念角再打开，需要重新选。可在书房的纪念册里收起已摆出的那件作品。 |
| 窗边画面没显示 | 先试试文本聊天和书房。检查网络和新版缓存。缺失人物或房间资源时仍可在书房里收回展示。 |
| 看不到新稿 | 她需要有材料、时间和允许的活动。检查是否搁下该篇、暂停练习或暂停探索。打开和刷新只查看进展。详见[书房](AT_THE_WINDOW.md)。 |
| 发送中断或书房提示状态已变 | 先重新打开，核对是否已经交付。对原消息用「重试回复」，书房重新查看目标页和稿次。长篇原文留好自己的副本。 |
| 声音突兀、读错或等待太久 | 先停止，切回潮声、本机中文或关掉「语音朗读」。切到安静陪伴也会停播停录。朗读无需打开麦克风。 |
| 看到别人的材料、撤回的内容再次出现，或提示长篇存档无法核对 | 停止在这台设备提交，记下时间、页面、操作顺序和版本。维护者先保留当前状态，按下文排查。不要清库、复制私人正文或发出口令。 |

## 维护者先核对哪一套程序

**2026-12-21 23:27:20（北京时间）启用[第十一阶段正式程序](archive/records/2026-12-21-eleventh.md) `b196b6253b48`。** 发布目录为 `/opt/giftia-harness/r3-b196b6253b48`。恢复点 `/opt/giftia/data/releases/harness-r3-2a3pn5zw` 留有[第十阶段](archive/records/2026-12-21-tenth.md) `58d80e52a1a0` 的原文件和切换时的四份数据库副本。需要回到第十阶段时，按本次上线记录里的命令恢复程序，保留最新数据。后续若又有部署，先查[最新记录](archive/README.md)。

| 位置 | 用途 |
| --- | --- |
| `giftia-harness.service` | 唯一的正式对话服务。Harness `0.2.2-rc.3`，内部配置名 `isla-test`，正式站 `synthetic=false`。老名称为兼容保留。 |
| `/opt/giftia-harness/source` | 服务实际加载的程序。`harness/web` 是正式页面，`web` 下还提供清单和图标。`/opt/giftia-harness/r3-<提交前12位>` 是按版本保留的发布目录。 |
| `/var/lib/giftia-harness/release.json` | 当前运行路径和私有配置。只读取确实需要核对的字段。不要把整份清单或环境输出到日志。 |
| `/opt/giftia/config` | `settings.toml`、`persona.toml` 和同名 `.local.toml` 覆盖。保留 `/opt/giftia/.env`，发布默认不修改。 |
| `/opt/giftia/data/giftia.db` | 人物、记忆、日常、作品、共读与对话。不要同时启动第二个指向此库的实例。 |
| `/var/lib/giftia-harness` | `web.db` 保存网页任务等记录，`web-sessions.db` 保存会话，`web-revocations.db` 保存撤销记录。 |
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

- 正式网页缓存名为 `ella-shell-harness-v21`。旧客户端可能需要联网后关掉站点窗口再重开。先查 `sw.js`、`desk.js`、`desk.css` 是否与程序版本一致，别先让人清浏览器存储。旧版独有的本机记录可能随清理丢失。
- 站外不可用时，可在主机用 `curl -fsS -H 'Host: giftia.icu' -H 'X-Forwarded-Proto: https' http://127.0.0.1:8111/api/health` 区分源站和外部连接问题。未登录请求 `/api/web/room` 与 `/api/web/studio` 应返回 401。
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
4. 晚汐使用 `r8`，和潮声、涟漪、汐语、轻澜、浅夏并存。网页能力字段为 `voiceEighth`，本机选择值为 `xiyin-zh-r8`。可在设备端切换。服务器若需诊断解码开销，可在进程环境设 `GIFTIA_VOICE_SERIAL=1`，停用并行解码。`GIFTIA_SPEECH_INPUT=0` 关闭语音输入。模型文件、构建来源、同文试听和命令见[声音专项](VOICE_R8.md)。声音和中文接话训练都使用单独准备的样本。

## 程序更新、回退和数据恢复

**先区分恢复程序、恢复模型配置和恢复数据库。** 回退网页或对话服务要保留最新消息、作品、口令和撤销记录。旧数据库只用于单独的故障恢复，先保护故障时刻仍可读取的资料。

1. 发布前从[正式部署记录目录](archive/records/)核对最后一次程序提交与发布包。一轮可能有后续文档提交，分支最新提交不一定是发布的程序。按该次记录确认恢复目录、`commit` 和 `files.json`。有过之后的更新时，先确认没有跨越多次版本或认证变更。
2. 使用[本轮打包器](../harness/package_eleventh.py)时，需完整 Git 历史、该提交所在的远端跟踪分支、Python 3.11 以上和 Node.js。程序取自已提交的固定文件清单，声音增量按[晚汐构建步骤](VOICE_R8.md)产生，二者分别校验。示例假定在项目根目录，已检出对应版本，`$programCommit` 是发布记录中的完整提交号，`$voiceDelta` 指向本机 `r8.delta`，`$outputFolder` 是一个尚不存在的目录。

```powershell
python harness/package_eleventh.py --check-base
python harness/package_eleventh.py $outputFolder --commit $programCommit --eighth $voiceDelta
```

3. 在正式主机的独立目录核对传输后的摘要与 `release.json`，对照 `baseline.sha256` 检查源站的旧程序。本轮校验 109 份既有程序，其中 `giftia/lifespan.py` 新纳入清单，按当前源站 LF 换行校验。`installed.sha256` 核对 119 个正式程序文件。先解包到新的候选目录，检查依赖、服务账号的声音合成、旧配置与队列。第八版声音从浅夏增量安装到独立目录，保留所有旧版。不要将候选目录整体覆盖到运行目录。
4. 由相应候选版本的 [r3_deploy.py](../harness/r3_deploy.py) 执行切换。它会拿发布锁，等在途任务结束，记录各旧文件或原来不存在的路径，停服务后复查队列，再备份四份数据库。此次不传 `--refresh-defaults`。遇到异常先确认服务是否已自动恢复。发布工具自己不会替你确认提交和包来自同一份仓库，需要先核对摘要。
5. 只想回到第十阶段，按照本轮记录里的具体命令对对应目录执行 `--rollback`。恢复程序后核对公开页面版本、两条保护接口、登录状态、外部连接和定时备份。恢复程序不会回滚数据库。不要在旧程序上换搭档或改写新功能的数据。旧版只看到部分材料及原稿，无法表达新版本的完整授权历史。

### 特别留意一次回退中的多次操作

旧程序会保留授权的最终状态。在同一次回退中撤销又重新授权**同一个模型和服务**，两次记录可能看起来完全相同。回到第十一版后，请复核这些篇目的写作授权、书签、交流和合稿。对无法核实的记录，按[书房说明](SHARED_LIFE.md)单独处理。升级前后都要尊重已经撤销的内容。

### 保留日常资料

第十版不理解兴趣轨迹、纪念角和第三稿。它只能展示能核对的部分。旧版删除材料或暂停活动后，重新升级也要尊重它的决定。先核对[跨版本演练](../harness/evaluation/eleventh/studio.json)和[旧稿与纪念](INTERESTS.md)，不要在旧程序中手工改写新字段。

### 保护数据

- 检查点的四份 SQLite 副本分别做只读 `PRAGMA quick_check`，结果应为 `ok`。它只能发现部分存储问题，还需在隔离副本上核对身份、消息、撤销与材料权限。恢复演练时禁止真实上游、推送和外发。
- 同机定时热备与发布检查点不能覆盖主机丢失。异地全量自动备份仍在[总计划 O2](ROADMAP.md#3-任务台账)中。迁移前另行纳入回忆录、封存、附件、私有配置、证书及签名资料，按各自权限保管，避免把它们放进 Git、公开目录或工单。
- 若服务报告长篇存档无法核对，保留现库和已有副本，先查当前程序是否支持该存档格式及绑定标识。不要为了消除提示替换数据库或抹掉一整份书架。恢复前要查清故障后新增的消息和撤销操作如何保留。
- 个人口令、搭档绑定、模型和应用签名互相独立。日常发布无需重置口令。现有登录异常先排查会话和缓存，切勿用轮换口令做连通性测试。

## 再次开始开发时

1. [第十一阶段的对照和重放说明](../harness/evaluation/eleventh/README.md)提供不消耗上游请求的检查。先选关联场景。重点看撤销、换人和失败未交付时是否还能说起那件事。
2. 修改人物时分开记录本地动作、能送给模型的依据、模型原话和最后交付的内容。修改书房先在第十版留一份合成存档，重放一次旧写、新写、回退、再升级。修改网页时一起核对资产清单、缓存、断网重连、游客和旧窗口。
3. 发布时补上相应目录的记录，用本次实际程序与恢复目录更新[文档首页](README.md)。请保留旧版失败样本和未经测试的范围，方便判断后来解决了什么。
