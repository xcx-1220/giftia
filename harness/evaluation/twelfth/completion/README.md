# 第十二阶段补验材料

[读实验结果](../../../../docs/PHASE_12_FOLLOWUP.md) · [长期生活](../../../../docs/PHASE_12_LIVES.md) · [动作和设备](../../../../docs/PHASE_12_BODY.md) · [轻汀](voice/report.json)

全是原创或合成数据。`chat/` 下是两批独立故事、逐句决策、模型实际返回和离线重放。`initial` 是上线基线，`candidate` 先调接话，`updated` 为增加训练材料后，`final` 是增加保护后。`sealed_initial` 与 `sealed_final` 记录查看第二批结果以前的对照。`replayed_dev`、`rechecked` 是排查之后的重测。保留文件名以便复核采集顺序。

## 不联网核对

在项目根目录运行。语音复核读取固定台本和压缩记录，不会出声。`chat/cards.md` 是匿名比较，`review.json` 只记录一次机器评阅。`lives/`、`body/` 的复现步骤见上方专项报告。`voice/synthetic.json.gz` 按最初长测、未完成、连续完成的顺序保留三组原始数字记录。

```powershell
$env:PYTHONPATH = "$PWD;$PWD/harness"
$env:PYTHONUTF8 = "1"
$records = 'harness/evaluation/twelfth/completion'
python harness/fit_ordinary.py --check --report
python harness/check_dialogues12.py
python harness/voice_lab/final_session12.py
python harness/check_lives12_score.py --root "$records/lives" --check
python -m unittest harness.verify_language12 harness.check_lives12_preference harness.verify_ordinary harness.verify_rapport
python harness/verify_migration12.py
```

若要重新交付相同候选，选择新目录。`--program` 可选指向导出的 `00a9b62a074f` 版本根目录，固定故事和调用脚本保持相同，仅切换应用包。

```powershell
$work = New-Item -ItemType Directory -Path (Join-Path $env:TEMP ([guid]::NewGuid()))
python harness/final_dialogues12.py "$work/paired.jsonl"
python harness/final_dialogues12.py --sealed "$work/second.jsonl"
python harness/final_dialogues12.py --replay "$records/chat/resample.jsonl" "$work/played.jsonl"
python harness/final_dialogues12.py --replay "$records/chat/confirmation.jsonl" "$work/checked.jsonl"
```

`--preview` 仅检查对话脚本。`--live` 与 `--live-confirm` 分别向现有接口提交 24 次和 8 次请求，另行产生费用。重放归档不需要这些选项。复跑语音时按[轻汀说明](../../../../docs/VOICE_R9.md)准备环境并另选目录运行 `exchange_session.py`，`final_session12.py --import-traces` 只接受三个有明确顺序的原始文件。
