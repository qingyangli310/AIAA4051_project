# Generator v9 与文本 Verifier v9 的实时 Dev100 联调

在冻结的 Generation Dev100 上重新生成并验证。原始 Trace 和动作各 100/100 与存档一致，Verifier 判决 100/100 与单模块评估存档一致。

- Generator 生成 66/100 条成功路径，100/100 条 Trace 解析成功。
- Verifier 正确放行 61/66 条合法路径，误拦 5 条，错误放行为 0。
- 34/34 条撞墙路径被拦下，其中 32/34 条的首错步号和原因均正确。
- 合法性准确率 95%，Macro-F1 0.946，联合判决与诊断正确 93/100。

本结果只覆盖生成和验证。它测量模型反馈是否准确以及哪些候选会被送去修复。路径修复需要另行运行。

见 [原始联调报告](joint_report.json)、[逐条推理记录](records.jsonl)、[动作分支训练报告](movement_training_report.json) 和 [复现命令](../../docs/VERIFIER_TEXT_V9_RUNBOOK.md)。
