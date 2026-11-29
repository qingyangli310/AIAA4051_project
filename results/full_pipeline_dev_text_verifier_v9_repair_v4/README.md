# Generator v9、Verifier v9 与 Repair v4 的 Dev100 联调

HPC 实测完成 100/100 条，报错 0。每条样本的三个条件共享 Generator v9 的候选动作。两个反馈条件使用同一个反馈版 Repair v4，由 canonical Executor 给最终路径评分。

- `direct` 成功 66/100。直接执行 Generator v9 生成的动作。
- `self_feedback` 成功 75/100。Verifier v9 提供首错步号和原因。送修 39 条，修好 11 条原始失败，修坏 2 条原始成功，相比直接生成净增 9 条。
- `executor_feedback` 成功 78/100。Executor 提供首错步号和原因。送修并评估 34 条原始失败，修好 12 条。

34 条原始失败均为撞墙。模型全部拦下，32 条的首错步号与原因均正确。66 条原始成功中有 5 条被误送修，其中 2 条最终失败。Verifier 的 Macro-F1 为 0.946。

这是探索性 Dev100 结果。用作业 853633 的 Generator、原始 Flan-T5-base 和作业 909760 的逐步判别权重组成的 Verifier v9，以及锁定配置中 SHA-256 为 `827e8233061be5fb087431fcf2b90642244710be3f0b96a3ad65f4339a8557c3` 的反馈版 Repair v4。见[复现说明](../../docs/VERIFIER_TEXT_V9_RUNBOOK.md#与-repair-v4-联调)和[锁定配置](../../configs/final_pipeline_v4_locked.yaml)。

[HPC 汇总报告](report.json)中的 `$PROJECT_ROOT` 代表运行账号的 HPC 项目目录。此次归档包含汇总指标。
