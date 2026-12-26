# 没什么特别的一天 · 实验入口

首批记录保留原状。[补验目录](completion/README.md)提供两批新题、真实模型抽样与重放、人格新题、长测与设备复验。

[完整报告](../../../docs/PHASE_12_RESULTS.md) · [匿名试读](blind.md) · [对照表](key.json) · [选择与分歧](company.json) · [三年书房](studio.json) · [容量](studio_capacity.json) · [版本往返](return.json) · [两版耗时](local.json)

`same` 和 `transfer` 对应原题与迁移题。`eleven` 是上一版，`choices` 关闭新措辞筛选，`twelve` 走完整流程。`unseen` 另有 20 组原创故事，每组分别给出具体后文和多余尾句。`chat` 与 `followup` 为真实模型原始生成和当时送达的版本，`fixed` 为固定原上下文后的离线重放。`followup_preview` 只使用脚本。`pilot` 保存早期参数、迁移退步和第一次日常辨认失败。没有真人投票。

`living.json` 和 `outside.json` 保存九份连续生活和题目，配套压缩文件每行一条观察。`recognition.json` 分开比较旧题动作、加入顺序、只用陌生日常动作。第 60 至 180 天的第一列建立参照，210 至 360 天的第二列做匹配，不唯一就不猜。重复组与先听一段组共用一个标签。重新跑同题的结果要连同早期失败一起看。

## 本地重放

在根目录的 PowerShell 配置 `$env:PYTHONPATH = "$PWD;$PWD/harness"`。基线为 `b196b6253b48` 的独立导出目录 `harness/.stage1/twelfth-20261222/base`，至少包含 giftia、harness、web 与 config。建议在工作副本重放以保留已归档输出。

```powershell
python harness/fit_ordinary.py --check --report
python harness/twelfth_talk.py twelve --choices
python harness/twelfth_talk.py twelve
python harness/twelfth_talk.py twelve --transfer
python harness/ordinary_unseen.py twelve
python harness/compare_twelfth.py
python harness/twelfth_company.py
python harness/twelfth_lives.py --out harness/.stage1/twelfth-20261222/review
python harness/benchmark_eleventh.py --twelfth --base harness/.stage1/twelfth-20261222/base
python -m unittest harness.verify_ordinary harness.verify_familiarity harness.verify_studio_12 harness.verify_rollback8
```

以上不发付费模型请求。原始请求文件禁止覆盖。声音与界面分见[声音](../../../docs/VOICE_R9.md)、[房间](../../../docs/WINDOW_ART.md)和[书房专项](../../../docs/INTERESTS.md#checks-twelfth)。
